"""Detect tables by headers. Retain all rows and sources, including filtered rows."""
from collections import defaultdict
from pathlib import Path
import re
from normalize_variants import normalize_table
from tables import BANK, digest, norm, sheets, write
from keyword_authority import seal

LEVELS = ['绝对精准','相对精准','一般相关','泛相关','不相关','未收录']
KEYS = ['产品名称','用户画像','解决痛点','需插入','输出语言','尺寸','材质','产品优势','使用场景',
        '指定埋词','禁止使用的关键词','其他特殊要求','品牌','站点','尺寸位置','尺寸放置位置','数量','件数']
PRIORITIES = ['强对标竞品','对标竞品','竞品','']
LEVEL_ALIASES = {'一级精准关键词词根':1,'一级精准关键词':1,'一级精准':1,'一级关键词':1,
                 '二级关键词词根':2,'二级关键词':2,'二级精准':2,'二级精准关键词':2}


def num(v):
    val = str(v).strip().replace(',','')
    return int(val) if val.isdigit() else None


def task_key(s):
    k = re.sub(r'\([^)]*\)', '', norm(s)).strip() or norm(s).strip('() ')
    if k.startswith('埋词'):
        return '指定埋词'
    if '需插入' in norm(s):
        return '需插入'
    return k if k in KEYS else ''


def variants(tables, issues):
    sources = []
    for sh in tables:
        for i,row in enumerate(sh['rows'][:20]):
            h = [str(x).strip() for x in row['values']]
            if '父体SKU' not in h or 'MSKU' not in h:
                continue
            rows = []
            for r in sh['rows'][i+1:]:
                v = (r['values']+['']*len(h))[:len(h)]
                if not any(v[h.index(k)] for k in ('父体SKU','MSKU')):
                    continue
                rows.append(dict(row=r['row'], values=v))
            if rows:
                t = dict(source=sh['source'], sheet=sh['sheet'], headers=h, rows=rows)
                sources.append((int('属性1' in h)*2+int('运营' in sh['sheet']), t))
            break
    if not sources:
        return normalize_table({'headers':[], 'rows':[]})
    # Prefer the operating sheet for physical attribute-unit pairs. Never merge by row number.
    sources.sort(key=lambda t: -t[0])
    def identity(t,r):
        return tuple(r['values'][t['headers'].index(k)] for k in ('父体SKU','MSKU'))
    records = []
    for _,table in sources:
        keys = set(identity(table,r) for r in table['rows'])
        records.append((keys,table))
    base_keys,base = records[0]
    result = normalize_table(base)
    result['compared_tables'] = []
    ids = {identity(base,r):r for r in base['rows']}
    for keys,t in records[1:]:
        result['compared_tables'].append([t['source'],t['sheet'],len(keys)])
        if keys != base_keys:
            issues.append({'code':'sku_tables_differ','source':t['sheet'],
                           'missing_in_primary':sorted(keys-base_keys),'only_in_primary':sorted(base_keys-keys)})
        for r in t['rows']:
            key = identity(t,r)
            if key not in ids:
                continue
            for field in ('品牌','分类','属性','实际'):
                if field in t['headers'] and field in base['headers']:
                    a = r['values'][t['headers'].index(field)]
                    b = ids[key]['values'][base['headers'].index(field)]
                    if a and b and a != b:
                        issues.append({'code':'sku_field_conflict','key':key,'field':field,'values':[a,b]})
    return result


def prepare(files, folder):
    tables, sources = [], []
    for i, f in enumerate(files):
        sources.append(dict(file=Path(f).name, sha256=digest(f)))
        for sh in sheets(f):
            sh['file_index']=i
            tables.append(sh)
    p = dict(version=4,sources=sources,bank_sha256=digest(BANK),task={},task_refs={},keywords=[],
             roots=[],competitors=[],brands=[],forbidden=[],issues=[],sheets=[])
    for sh in tables:
        rows, title = sh['rows'], sh['sheet']
        def ref(r):
            return [sh['file_index'],title,r['row']]
        p['sheets'].append(dict(file=sh['file_index'], sheet=title, rows=len(rows),
                              hidden_rows=sum(r['hidden'] for r in rows), check_cells=len(sh.get('check_cells',[]))))
        if '任务' in title or sum(bool(task_key(r['values'][0])) for r in rows if r['values']) >= 3:
            for r in rows:
                if len(r['values'])<2:
                    continue
                label,val=r['values'][:2]
                key=task_key(label)
                if not key or not val:
                    continue
                p['task_refs'].setdefault(key,[]).append(dict(source=ref(r),original=label,value=val))
                if key=='禁止使用的关键词':
                    p['forbidden']+=val.splitlines()
                if key in p['task'] and p['task'][key]!=val:
                    p['issues'].append({'code':'task_conflict','field':key})
                else:
                    p['task'][key]=val.strip()
        headerless = title.strip()=='词根' and rows and rows[0]['values'][0] not in ('词根','词语')
        if headerless:
            for r in rows:
                if r['values'][0].strip():
                    p['roots'].append(dict(id='R'+str(len(p['roots'])+1),raw=r['values'][0].strip(),
                        level=None,attribute='',source=ref(r),origin='任务词根',hidden=r['hidden']))
            continue
        for i,r in enumerate(rows[:20]):
            h = [str(s).strip() for s in r['values']]
            if '关键词' in h and any(x in h for x in ('相关性','月搜索量','ABA周排名')):
                kind = 'kw'
            elif ('词语' in h or '词根' in h) and ('关键词性' in h or '属性' in h or title=='词根'):
                kind = 'root'
            elif '商品标题' in h or '产品卖点' in h:
                kind = 'comp'
            elif '品牌' in h and norm(title) in ('brands','品牌','品牌库'):
                kind = 'brand'
            elif '违规词' in h or '敏感词' in h or ('关键词' in h and title in ('售后类','销售类')):
                kind = 'ban'
            else:
                continue
            for row in rows[i+1:]:
                d=dict(zip(h,row['values']))
                if kind in ('kw','root'):
                    target = p['keywords'] if kind=='kw' else p['roots']
                    raw = d.get('关键词','') if kind=='kw' else d.get('词语') or d.get('词根','')
                    if not raw.strip():
                        continue
                    tag = d.get('相关性' if kind=='kw' else '关键词性','').strip()
                    record = dict(id=('K' if kind=='kw' else 'R')+str(len(target)+1),
                        raw=raw.strip(),level=LEVELS.index(tag)+1 if tag in LEVELS else LEVEL_ALIASES.get(tag),
                        label=tag,source=ref(row),attribute=d.get('属性',''),hidden=row['hidden'],
                        aba=num(d.get('ABA周排名') or d.get('ABA排名')),volume=num(d.get('月搜索量')))
                    if kind=='root':
                        record.update(frequency=num(d.get('出现频次')),percentage=d.get('百分比',''),
                                      root=d.get('词根','') or raw.strip(),translation=d.get('语境翻译',''))
                    if '疑似品牌' in tag:
                        p['brands'].append(raw)
                    target.append(record)
                elif kind=='comp':
                    typ=d.get('竞品类型','').strip()
                    if not(d.get('产品卖点') or d.get('商品标题')):
                        continue
                    p['competitors'].append(dict(source=ref(row),asin=d.get('ASIN'),type=typ,
                        rank=PRIORITIES.index(typ)+1 if typ in PRIORITIES else None,
                        title=d.get('商品标题'),bullets=d.get('产品卖点'),brand=d.get('品牌')))
                    if d.get('品牌'):
                        p['brands'].append(d['品牌'])
                elif kind=='brand' and d.get('品牌'):
                    p['brands'].append(d['品牌'])
                elif kind=='ban':
                    p['forbidden'].append(d.get('违规词') or d.get('敏感词') or d.get('关键词') or '')
            break
    p['keywords'].sort(key=lambda k:(k['level'] or 99,k['aba'] or float('inf'),
        -(k['volume'] if k['volume'] is not None else -1)))
    p['competitors'].sort(key=lambda r:r['rank'] or 99)
    for name in ('keywords','roots'):
        dup=defaultdict(list)
        for rec in p[name]:
            dup[norm(rec['raw'])].append(rec)
        for k,rs in dup.items():
            levels={r['level'] for r in rs if r['level']}
            if len(levels)>1:
                p['issues'].append(dict(code='rank_conflict',raw=k,ids=[r['id'] for r in rs]))
    p['variants']=variants(tables,p['issues'])
    p['summary']=dict(keywords=len(p['keywords']),roots=len(p['roots']),
        keyword_roots=sum(r.get('origin')!='任务词根' for r in p['roots']),
        task_roots=sum(r.get('origin')=='任务词根' for r in p['roots']),
        hidden_roots=sum(k['hidden'] for k in p['roots']),competitors=len(p['competitors']),
        unique_bullet_texts=len({norm(c['bullets']) for c in p['competitors'] if c['bullets']}),
        **p['variants']['summary'])
    write(folder/'sheets.json',tables)
    write(folder/'variants.json',p['variants'])
    p['authority_sha256']=seal(p)
    write(folder/'prepared.json',p)
    return p

