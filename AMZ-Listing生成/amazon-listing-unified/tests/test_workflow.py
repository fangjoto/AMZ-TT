"""Run with python -B -m unittest discover -s tests from skill root."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from tables import bank, norm, read
from intake import prepare
from normalize_variants import normalize_table
from st import generate
from check_copy import short_check, audit
from run import skeleton, finalize


def r(raw,g=1,**extra):
    return {'raw':raw, 'level':g,'fact':'F1',**extra}


class SearchTerms(unittest.TestCase):
    def test_new_before_reused_and_order(self):
        src=[r('fabric',4),r('applique',2),r('sew',3),r('floral'),r('ornaments',1)]
        out=generate(src,dict(title='FLORAL   applique',highlights='sew'),[])
        self.assertEqual(out['text'],'ornaments fabric floral applique sew')
        self.assertEqual(out['reused'],['floral','applique','sew'])

    def test_covered_only(self):
        self.assertEqual(generate([r('bag',2),r('pouch')],dict(t='Bag Pouch'),[])['text'],'pouch bag')

    def test_unknown_forbidden_unrelated(self):
        src=[r('false',5),r('holiday',6),r('unverified',2,fact=''),r('unrated',None),
             r('Acme'),r('AＣME'),r('impossible'),r('zipper')]
        out=generate(src,{},['acme','impossible'])
        self.assertEqual(out['text'],'zipper holiday')
        self.assertEqual(len(out['excluded']),6)

    def test_250_exact_with_fallback(self):
        src=[r('bag',2),r('pouch',1)]+[r('item%03d'%i,3) for i in range(36)]
        out=generate(src,dict(t=' '.join(k['raw'] for k in src)),[])
        self.assertTrue(out['reused'])
        self.assertEqual(out['character_count'],len(out['text']))
        self.assertLessEqual(len(out['text']),250)
        long=[r('term%03d'%i,2) for i in range(30)]+[r('zippercase')]
        out=generate(long,dict(t='zippercase'),[])
        self.assertEqual(out['character_count'],250)
        self.assertEqual(out['reused'],['zippercase'])
        self.assertNotIn('  ',out['text'])

    def test_budget_boundary(self):
        s=[r('zipper'),r('kit',2),r('tools',2)]
        self.assertEqual(generate(s,{},[],9)['text'],'kit tools')
        self.assertEqual(generate(s,{'t':'kit tools'},[],9)['text'],'zipper')
        self.assertEqual(generate([r('工具')],{},[],2)['remaining'],0)
        with self.assertRaises(ValueError):
            generate(s,{},[],251)

    def test_word_boundary_and_family(self):
        src=[r('bag',family='bag'),r('bags',family='bag'),r('Bag'),r('bag case'),r('zipper')]
        out=generate(src,dict(t='Bags zippered'),[])
        self.assertIn('zipper',out['added'])
        self.assertEqual(len(out['text'].split()),len(set(out['text'].split())))
        self.assertFalse('bags' in out['text'].split() and 'bag' in out['text'].split())

    def test_conflict_and_adjacent_ban(self):
        out=generate([r('A',1),r('a',2),r('free'),r('shipping'),r('case')],{},['free shipping'])
        self.assertNotIn('a',out['text'].split())
        self.assertNotIn('free shipping',out['text'])
        self.assertIn('case',out['text'])

    def test_insufficient_never_pads(self):
        out=generate([r('CASE'),r('case'),r('bag',2)],{},[])
        self.assertEqual(out['text'],'case bag')
        self.assertEqual(out['remaining'],242)

    def test_refill_after_adjacency(self):
        result=generate([r('zipper'),r('storage'),r('pockets')],{},['zipper storage'],14)
        self.assertEqual(result['text'],'zipper pockets')
        self.assertEqual(result['remaining'],0)

    def test_phrase_overlaps(self):
        result=generate([r('tool pouch'),r('pouch'),r('zipper')],{},[],16)
        self.assertEqual(result['text'],'pouch zipper')

    def test_primary_form_before_lower_grade_spelling(self):
        result=generate([r('bags',4,family='bag'),r('bag',1,family='bag')],{'title':'Bags'},[])
        self.assertEqual(result['text'],'bag')

    def test_complete_reuse_in_priority_order(self):
        result=generate([r('storage',2,aba=1),r('bags',1,aba=500),r('tools',1,aba=2)],
                        {'title':'bags storage tools'},[])
        self.assertEqual(result['text'],'tools bags storage')

    def test_ambiguous_measurements(self):
        v=normalize_table({'headers':['父体SKU','MSKU','属性1','属性单位','实际'],
                           'rows':[['P','A',9,'in','9 x 5 in']]})
        self.assertNotIn('actual_length_conflict',[x['code'] for x in v['issues']])

    def test_unknown_or_absent_input(self):
        self.assertEqual(generate([],{},[])['text'],'')
        self.assertNotEqual(generate([r('bag')],{'x':'bag'},[])['input_snapshot'],
                            generate([r('bag')],{'x':'bags'},[])['input_snapshot'])


class IntakeAndDraft(unittest.TestCase):
    def test_positional(self):
        v=normalize_table({'headers':['父体SKU','MSKU'],'rows':[['P','Ab  C'],['P','Ab C']]})
        self.assertEqual(v['summary']['unique_variants'],2)
        self.assertEqual(v['variants'][0]['msku'],'Ab  C')

    def test_format(self):
        good='🧵【Material】The bag has a fabric lining, so you can keep tools in a separate pocket'
        self.assertFalse(short_check(good)[0])
        for bad in [good+'.',good.replace('bag','case-bag'),good.replace('bag','手袋'),
                    good.replace('】','】 '),good.replace('Material','a'*21),good.replace(',',''),good[1:],good*2]:
            self.assertTrue(short_check(bad)[0],bad)
        self.assertFalse(short_check('🎒【Item】'+('a'*12)+', '+('b'*129))[0])

    def test_bank(self):
        self.assertIn('review',set(map(norm,bank())))

    def test_pipeline(self):
        with TemporaryDirectory() as root:
            out=Path(root)
            paths=[]
            for name,source in [('任务表','产品名称（绝对精准）,Canvas Bag\n解决痛点（部分对应下面优势解决）,整理\n输出语言,美式英语\n'),
                ('关键词','关键词,相关性,ABA周排名,月搜索量\nbag,相对精准,30,999\ncanvas,相对精准,2,32\ncase,绝对精准,,3\n'),
                ('词表','词语,关键词性,属性\nbag,绝对精准,品类\ncanvas,相对精准,材料\npocket,一般相关,结构\n'),
                ('产品表','父体SKU,MSKU,品牌,属性1,属性单位\nP,P-A,MODA,Red,颜色\nP,P-B,MODA,Blue,颜色\n')]:
                path=out/(name+'.csv')
                path.write_text(source,encoding='utf-8-sig')
                paths.append(path)
            p=prepare(paths,out)
            self.assertEqual([x['raw'] for x in p['keywords']],['case','canvas','bag'])
            self.assertEqual(p['task']['产品名称'],'Canvas Bag')
            t=skeleton(p)
            t['policy']['approved']={'R1':'F1','R2':'F2','R3':'F3'}
            t['shared']['highlights']='Lined interior, adjustable shoulder strap'
            t['shared']['points']=[e+'【Fit '+str(i)+'】Lay out your tools on a table, then check the width before packing' for i,e in enumerate('🧵📏🎒🛠🧩🎨✨💼📦🚲')]
            for i,q in enumerate(t['shared']['qas']):
                q.update(question=f'Where is compartment {i}?',answer='Check the pocket on the inside.',source='F3',note='核对')
            for i,c in enumerate(t['shared']['scenarios']):
                c.update(title=f'Scene {i}',text='Carry tools in a fabric bag.')
            for v in t['variants']:
                v.update(title='MODA Canvas Bag',description='Canvas bag for hand tools.')
            s=finalize(p,t,out)
            self.assertTrue(s['mechanical_passed'],read(out/'audit.json')[0]['errors'])
            self.assertEqual(read(out/'audit.json')[0]['st']['text'],'pocket bag canvas')
            t['variants'][0]['msku']='wrong'
            with self.assertRaises(ValueError):
                finalize(p,t,out)

