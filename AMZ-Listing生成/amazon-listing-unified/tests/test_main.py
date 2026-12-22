"""Exercise the project CLI with a synthetic two-variant product."""
import io
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from main import main
from tables import read, write, digest


class Project(unittest.TestCase):
    def command(self, step, *args, expected=0):
        log = io.StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            result = main([step, '--project', str(self.project), *map(str, args)])
        self.assertEqual(result, expected, log.getvalue())
        return log.getvalue()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / '新项目 A'
        self.runs = self.project / 'runs'
        self.source = self.root / '产品.csv'
        self.source.write_text('父体SKU,MSKU\nDEMO,A\nDEMO,B\n', encoding='utf-8-sig')
        self.keywords = self.root / '关键词.csv'
        self.keywords.write_text('关键词,相关性\ncanvas bag,绝对精准\n', encoding='utf-8-sig')
        self.command('start', self.source, self.keywords)
        self.drafts = self.project / 'drafts.json'
        self.data = read(self.drafts)

    def complete(self):
        shared = self.data['shared']
        shared['highlights'] = 'Lined interior, adjustable shoulder strap'
        shared['points'] = [f'{icon}【Fit {i}】Lay out your tools on a table, then check the width before packing'
                            for i, icon in enumerate('🧵📏🎒🛠🧩🎨✨💼📦🚲')]
        for i, q in enumerate(shared['qas']):
            q.update(question=f'Where is compartment {i}?', answer='Check the inside.', source='F3', note='核对')
        for i, c in enumerate(shared['scenarios']):
            c.update(title=f'Scene {i}', text='Carry tools in a fabric bag.')
        for v in self.data['variants']:
            v.update(title='Canvas Bag', description='Canvas bag for hand tools.')

    def test_start_plan(self):
        self.assertEqual(len(read(self.runs / '001/highlights.json')), 2)
        self.command('start', self.source, expected=2)
        self.command('plan')
        self.assertEqual(read(self.runs / '002/state.json')['status'], 'awaiting_copy')
        self.assertEqual(self.data, read(self.drafts))

    def test_failure_then_delivery(self):
        self.command('finish', expected=1)
        self.assertTrue((self.runs / '002/audit.json').exists())
        self.assertFalse((self.runs / '002/delivery.zip').exists())
        self.complete()
        alternative = self.root / 'alt.json'
        write(alternative, self.data)
        summary = self.root / 'notes.md'
        summary.write_text('已审阅', encoding='utf-8')
        self.command('finish', '--drafts', alternative, '--summary', summary)
        path = self.runs / '003/delivery.zip'
        self.assertEqual(digest(path), read(self.runs / '003/state.json')['delivery_sha256'])
        with ZipFile(path) as archive:
            self.assertEqual(set(archive.namelist()),
                             {'listing.csv', 'coverage.csv', 'Listing.html', 'drafts.txt', 'analysis.md'})
            self.assertIn('DEMO,B,', archive.read('listing.csv').decode('utf-8-sig'))
            self.assertEqual(archive.read('analysis.md').decode('utf-8'), '已审阅')
        self.assertNotEqual(read(self.drafts), self.data)
        self.assertFalse(read(self.runs / '002/state.json')['mechanical_passed'])

    def test_changed_source(self):
        self.source.write_text('changed')
        self.command('finish', expected=2)
        self.assertIn('源文件已变化', read(self.runs / '002/state.json')['error'])

    def test_snapshot(self):
        write(self.project / 'input/prepared.json', {})
        self.command('plan', expected=2)
        self.assertIn('快照已变化', read(self.runs / '002/state.json')['error'])

    def test_msku(self):
        self.data['variants'][0]['msku'] = 'other'
        write(self.drafts, self.data)
        self.command('finish', expected=2)
        self.assertFalse((self.runs / '002/delivery.zip').exists())

    def test_summary_guard(self):
        self.complete()
        write(self.drafts, self.data)
        self.command('finish', '--summary', self.source, expected=2)
        self.assertFalse((self.runs / '002/delivery.zip').exists())
