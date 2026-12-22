"""V4 invariants use generated fixtures only."""
import sys
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run import prepare, planning, skeleton
from highlights_optimizer import dimensions,dimension,check_size,check_quantity,optimize
from keyword_combination import overlap,match
from keyword_authority import resolve,verify
from keyword_coverage import priority
from st import standalone


def fixture(tmp):
    files=[]
    for name,value in [
        ('任务表','产品名称,Leaf Pattern Patch\n尺寸,10.50in*7.25in，1pc\n需插入,仅缝制，不可熨贴\n输出语言,美式英语\n'),
        ('主词','关键词,相关性,ABA周排名,月搜索量\nleaf pattern denim patch,绝对精准,,\n3d leaf patch,绝对精准,125,50\nlace fabric patches,一般相关,750,30\n'),
        ('Unique Words','词语,出现频次,百分比,属性,关键词性,词根,语境翻译\nleaf,30,4.00%,主体,绝对精准,leaf,树叶\npattern,21,0.028,工艺,一般相关,pattern,图案\ndenim,15,0.02,材料,绝对精准,denim,牛仔布\npatch,60,0.08,核心,一般相关,patch,贴花\n3d,12,0.016,形态,绝对精准,3d,立体\nlace,45,0.06,材质,一般相关,lace,蕾丝\nfabric,24,0.032,材质,一般相关,fabric,布料\npatches,33,0.044,载体,一般相关,patches,布贴\nblue,20,1%,颜色属性,泛相关,blue,蓝色\niron,30,0.1,操作,泛相关,iron,熨烫\nvoyage,4,0.1,主题,未收录,voyage,旅行\nwater,5,0.1,主题,不相关,water,水\nunfinished,5,0.1,未知,,unfinished,空白\n')]:
        path=tmp/(name+'.csv')
        path.write_text(value,encoding='utf-8-sig')
        files.append(path)
    return prepare(files,tmp)


class Regression(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=fixture(Path(tmp.name))
        self.v={'attribute_label_raw':'Red','attributes':[{'kind':'color'}]}
    def test_intake(self):
        r=self.p['roots'][0]
        self.assertEqual((r['frequency'],r['percentage'],r['root'],r['translation']),(30,'4.00%','leaf','树叶'))
        self.assertEqual(self.p['keywords'][0]['raw'],'3d leaf patch')
    def test_seal(self):
        verify(self.p)
        self.p['roots'][4]['level']=5
        with self.assertRaises(ValueError):
            verify(self.p)
    def test_review_only_for_level_six(self):
        for k in ('R1','R9','R12','R13','K1'):
            with self.assertRaises(ValueError):
                resolve(self.p,self.v,{},dict(review={k:{'use':True,'reason':'test'}}))
        z=resolve(self.p,self.v,{},dict(review={'R11':{'use':True,'reason':'test'}}))
        self.assertEqual([r['id'] for r in z['roots'] if r['ai_reviewed']],['R11'])
        self.assertTrue(z['roots'][10]['eligible'])
    def test_no_whitelist(self):
        a=resolve(self.p,self.v,{},dict(approved={'R1':'one','R5':None}))
        self.assertTrue(a['roots'][4]['eligible'])
        self.assertEqual(a['roots'][4]['level'],1)
        self.assertFalse(any(x['eligible'] for x in a['roots'][8:]))
        self.assertIn('固定方式',a['roots'][9]['restriction'])
        with self.assertRaises(ValueError):
            resolve(self.p,self.v,{},dict(approved={'R13':{'level':1}}))
    def test_explicit_restriction(self):
        with self.assertRaises(ValueError):
            resolve(self.p,self.v,{},dict(conflicts={'R5':{'reason':'unknown'}}))
        a=resolve(self.p,self.v,{},dict(conflicts={'R5':{'kind':'用户明确排除','source':'当次指令','reason':'该款另有说明'}}))
        self.assertFalse(a['roots'][4]['eligible'])
        self.assertEqual(a['roots'][4]['level'],1)
    def test_size_parse(self):
        for raw,expected in [('10.50in*7.25in，1pc','10.50 x 7.25 in'),('1/2 inch','1/2 in'),
                             ('3-inch','3 in'),('4 × 3 × 2 cm','4 x 3 x 2 cm'),('1 Pc','')]:
            self.assertEqual(dimension(raw),expected)
        self.assertTrue(check_size('2 x 3 in','highlights','','12 x 3 in'))
        self.assertTrue(check_size('2 x 3 in','highlights','','2 x 3 in 2 x 3 in'))
        self.assertFalse(check_size('2 x 3 in','title','test 2 x 3 inches',''))
        self.assertTrue(check_size('2 x 3 in','highlights','test 2 x 3 inches','2 x 3 in'))
        self.assertEqual(dimensions(self.p,{'size_position':'标题'},{}),('10.50 x 7.25 in','title'))
    def test_quantity(self):
        self.assertFalse(check_quantity(self.p['task'],{},'Brand 1 Pc Red'))
        self.assertTrue(check_quantity(self.p['task'],{},'Brand Red'))
        self.assertTrue(check_quantity({},dict(attributes=[dict(kind='quantity',value=12,unit='pcs')]),'42 PCS'))
        self.assertFalse(check_quantity({'数量':'12 PCS'},{},'Pack of 12'))
    def test_combination_and_coverage(self):
        t=skeleton(self.p)
        plan=planning(self.p,t)[0][3]
        self.assertEqual('3d leaf pattern denim patch',plan['anchor'])
        self.assertEqual(len(plan['options']),4)
        for option in plan['options']:
            h=option['text']
            self.assertTrue(h.startswith('10.50 x 7.25 in 3d leaf pattern denim patch'))
            self.assertLessEqual(len(h),125)
            self.assertEqual(option['characters'],len(h))
            self.assertEqual(match('3d leaf patch',h),'组合覆盖')
            self.assertEqual(match('leaf pattern denim patch',h),'原型完整覆盖')
            self.assertEqual(len(option['roots']),len(set(option['roots'])))
        self.assertEqual(match('raspberry leaf',h),'部分覆盖')
        self.assertEqual(match('raspberry clouds',h),'未覆盖')
    def test_one_token_and_order(self):
        self.assertEqual(overlap(('patches','for','jackets'),('leaf','patches')),('leaf','patches','for','jackets'))
        self.assertIsNone(overlap(('a','b'),('b','a')))
    def test_missing_primary(self):
        auth=resolve(self.p,self.v,{},{})
        m=priority(auth,['3d leaf','patch','leaf pattern denim patch'])
        self.assertEqual([r['raw'] for r in m],['3d leaf patch'])
        self.assertEqual(m[0]['status'],'组合覆盖')
    def test_no_excluded_reconstruction(self):
        for g in (5,6):
            p=deepcopy(self.p)
            p['keywords']=[dict(id='K1',raw='leaf denim',level=g,source=[1,'sheet',2])]
            for o in optimize(resolve(p,self.v,{},{}))['options']:
                self.assertNotIn('leaf denim',o['text'])
    def test_st_auto(self):
        rows=[dict(raw=w,level=l) for w,l in [('pouch',2),('zipper',1),('zippercase',4),('unknown',None),('wrong',5),('blank',6)]]
        a=standalone(dict(roots=rows,fields={'title':'Pouch'}))
        self.assertEqual(a['added'],['zipper','zippercase'])
        self.assertEqual(a['reused'],['pouch'])

