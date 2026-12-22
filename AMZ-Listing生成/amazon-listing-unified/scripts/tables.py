"""Read customer files without modifying or executing them. Python 3.10+."""
import csv
import hashlib
import json
import posixpath
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / 'assets' / '敏感词-词库.xlsx'


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def norm(s):
    return ' '.join(unicodedata.normalize("NFKC", str(s or '')).casefold().split())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def col(s):
    n = 0
    for ch in s:
        if not ch.isalpha():
            break
        n = n*26 + ord(ch.upper()) - 64
    return n-1


def sheets(source):
    path = Path(source)
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as f:
            yield dict(source=path.name, sheet=path.stem, rows=[
                dict(row=i, values=r, hidden=False) for i, r in enumerate(csv.reader(f), 1)])
        return
    if path.suffix.lower() not in ('.xlsx', '.xlsm'):
        raise ValueError(f'请先转换为 XLSX 或 UTF-8 CSV：{path.name}')
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    rel = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    def rich(node):
        return ''.join(t.text or '' for t in node.iter(ns+'t'))
    with zipfile.ZipFile(path) as book:
        def xml(p):
            return ET.fromstring(book.read(p))
        strings = [rich(e) for e in xml('xl/sharedStrings.xml')] if 'xl/sharedStrings.xml' in book.namelist() else []
        links = {e.attrib['Id']: e.attrib['Target'] for e in xml('xl/_rels/workbook.xml.rels')
                 if e.attrib.get('TargetMode') != 'External'}
        for sheet in xml('xl/workbook.xml').find(ns+'sheets'):
            file = posixpath.normpath(posixpath.join('xl', links[sheet.attrib[rel]])).lstrip('/')
            if not file.startswith('xl/worksheets/'):
                continue
            rows, errors, formulas = [], [], {}
            for r in xml(file).iter(ns+'row'):
                cells = {}
                for c in r.iter(ns+'c'):
                    ref = c.attrib['r']
                    val = c.findtext(ns+'v', '')
                    form = c.find(ns+'f')
                    if form is not None:
                        formulas[ref] = form.text
                        if not val:
                            errors.append(ref)
                    kind = c.get('t')
                    if kind == 's' and val:
                        val = strings[int(val)]
                    if kind == 'inlineStr':
                        val = rich(c)
                    if kind == 'e':
                        errors.append(ref)
                        val = ''
                    if val != '':
                        cells[col(ref)] = val
                if cells:
                    rows.append(dict(row=int(r.attrib['r']), hidden=r.get('hidden') in ('1','true'),
                                     values=[cells.get(i, '') for i in range(max(cells)+1)]))
            yield dict(source=path.name, sheet=sheet.get('name'), state=sheet.get('state','visible'),
                       rows=rows, formulas=formulas, check_cells=errors)


def bank():
    return [r['values'][0].strip() for sh in sheets(BANK) for r in sh['rows'][1:]
            if r['values'][0].strip()]


def forbidden_words(prepared, allowed_brand=''):
    return set(filter(None, (norm(x) for x in
        bank() + prepared.get('forbidden', []) +
        [b for b in prepared.get('brands', []) if norm(b) != norm(allowed_brand)])))


def scan_regex(words):
    patterns = []
    for w in sorted(set(map(norm, words)), key=lambda t: (-len(t), t)):
        if not w:
            continue
        v = re.escape(w)
        if re.match('[a-z0-9]', w):
            v = r'(?<![a-z0-9])' + v
        if re.search('[a-z0-9]$', w):
            v += r'(?![a-z0-9])'
        patterns.append(v)
    return re.compile('|'.join(patterns) or '(?!)')


def words(s):
    return re.findall(r'[^\W_]+', norm(s))


def hits(phrase, s):
    return len(scan_regex([phrase]).findall(norm(s)))

