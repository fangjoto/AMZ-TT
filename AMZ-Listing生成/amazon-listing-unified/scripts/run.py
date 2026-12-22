"""Individual Listing stages for local use and the project entry point in main.py."""
import argparse
import csv
import json
import sys
from pathlib import Path
from tables import BANK, digest, read, write
from keyword_authority import verify,resolve
from keyword_combination import index
from highlights_optimizer import dimensions,optimize
from keyword_coverage import safe,coverage
from editor import render
from intake import prepare
from check_copy import audit
from st import standalone


def identities(p):
    return p['variants']['variants'] or [dict(variant_id='single',msku=None,parent_sku=None)]


def skeleton(p):
    return dict(shared=dict(highlights='',points=['']*10,pick=[1,2,3,4,5],
                qas=[dict(question='',answer='',status='unconfirmed',source='',note='') for _ in range(10)],
                scenarios=[dict(title='',text='') for _ in range(5)],must=[]),
                policy=dict(families={},review={},conflicts={},anchors=[],brands=[],forbidden=[],priority=[],limit=250),
                variants=[dict(variant_id=v['variant_id'],parent_sku=v.get('parent_sku'),msku=v.get('msku'),
                    title='',description='',review={},conflicts={}) for v in identities(p)])


def planning(p,data):
    verify(p)
    if digest(BANK)!=p['bank_sha256']:
        raise ValueError('敏感词库版本不同，请重新接收资料')
    expected=identities(p)
    variants=data['variants']
    by_id={v['variant_id']:v for v in variants}
    if len(variants)!=len(by_id) or set(by_id)!={v['variant_id'] for v in expected}:
        raise ValueError('子体清单重复、缺失或含库外子体，请对照 variants.json')
    policy=data.get('policy',{})
    bundles=[]
    for v in expected:
        local=by_id[v['variant_id']]
        if any(local.get(k)!=v.get(k) for k in ('parent_sku','msku')):
            raise ValueError(f"{v['variant_id']} 父体SKU 或 MSKU 错配")
        d={**data.get('shared',{}),**local}
        auth=resolve(p,v,d,policy)
        size,pos=dimensions(p,d,policy,v)
        plan=optimize(auth,size,pos,d.get('title',''),d.get('anchors',policy.get('anchors',[])))
        mode=d.get('highlight_mode') or ('manual' if d.get('highlights','').strip() else 'auto')
        if mode not in ('manual','auto','A','B','C','D'):
            raise ValueError('无效的亮点模式')
        if mode!='manual' and plan['text']:
            d['highlights']=next((o['text'] for o in plan['options'] if o['mode']==mode),plan['text'])
        plan.update(mode=mode,selected=d.get('highlights',''),variant_id=v['variant_id'],
                    explicit_anchors=d.get('anchors',policy.get('anchors',[])),
                    parent_sku=v.get('parent_sku'),msku=v.get('msku'))
        bundles.append((v,d,auth,plan))
    return bundles


def plan_report(p,bundles,out):
    write(out/'combinations.json',index(p['keywords'],p['roots']))
    write(out/'highlights.json',[z[3] for z in bundles])


def finalize(p,data,out):
    bundles=planning(p,data)
    plan_report(p,bundles,out)
    report=[]
    entries=[]
    listing=[]
    rows=[]
    for v,d,auth,plan in bundles:
        result=audit(p,d,v,data.get('policy',{}),auth)
        report.append(result)
        entries.append((d,result,auth))
        st=result['st']
        pending=bool(result['errors'] or result['warnings'] or p['issues'])
        lines=[f"父体SKU　{v.get('parent_sku') or '未提供'}",f"MSKU　{v.get('msku') or '未提供'}",
               '草稿 · 有项目待复核' if pending else '草稿 · 请复核商品事实',
               '主标题',d.get('title',''),'商品亮点',d.get('highlights',''),
               '十点描述 · 带表情选稿',*d.get('points',[]),'优选五点 · 纯文本',*result['primary'],
               '长描述',d.get('description',''),'五条卖家场景文案']
        for c in d.get('scenarios',[]):
            lines.extend([c.get('title',''),c.get('text','')])
        lines.append('问答候选 · 人工筛选')
        for q in d.get('qas',[]):
            status={'confirmed':'已确认','unconfirmed':'待确认','inferred':'推断建议'}.get(q.get('status'),'未标记')
            lines.extend([q.get('question',''),q.get('answer',''),'［'+status+'］'+q.get('note','')])
        lines.extend([f"ST · {len(st['text'])} / {st['limit']} 字符",st['text']])
        listing.append('\n\n'.join(lines))
        if not result['errors']:
            rows.append([v.get('parent_sku'),v.get('msku'),d['title'],d['highlights'],
                       *result['primary'],d['description'],st['text'],*d['points']])
    issues=p.get('issues',[])
    failures=sum(bool(a['errors']) for a in report)
    structural=any(x['code'] in ('sku_tables_differ','sku_field_conflict','task_conflict') for x in issues)
    state=dict(mode='finalize',variants=len(bundles),failed=failures,issues=issues,
               mechanical_passed=not failures and not structural,publish_verified=False,
               qa_review='pending_user_review',images='not_requested',
               warnings=sum(len(a['warnings']) for a in report),
               missing_primary=sum(len(a['missing_primary']) for a in report))
    write(out/'audit.json',report)
    coverage(p,entries,out)
    write(out/'state.json',state)
    (out/'drafts.txt').write_text('\n\n' + ('\n\n'+'═'*52+'\n\n').join(listing),encoding='utf-8-sig')
    if state['mechanical_passed']:
        with (out/'listing.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f)
            w.writerow(['父体SKU','MSKU','Title','Item Highlights',*[f'Bullet {i+1}' for i in range(5)],
                       'Description','ST',*[f'短描述 {i+1}' for i in range(10)]])
            w.writerows([[safe(x) for x in row] for row in rows])
        render(p,entries,[z[3] for z in bundles],out)
    return state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_subparsers(dest='mode',required=True)
    prep=modes.add_parser('prepare',help='读取任务表、关键词、产品和竞品，生成待填写结构')
    prep.add_argument('files',nargs='+',type=Path)
    prep.add_argument('--out',required=True,type=Path)
    plan=modes.add_parser('plan',help='按原始等级为每个子体计算亮点方案与包含关系')
    plan.add_argument('prepared',type=Path)
    plan.add_argument('--drafts',type=Path)
    plan.add_argument('--out',required=True,type=Path)
    final=modes.add_parser('finalize',help='检查实际文案，生成逐 MSKU 的 ST 和交付文件')
    final.add_argument('prepared',type=Path)
    final.add_argument('drafts',type=Path)
    final.add_argument('--out',required=True,type=Path)
    st=modes.add_parser('st',help='单独计算 ST，接收 JSON')
    st.add_argument('input',type=Path)
    st.add_argument('--out',type=Path)
    a=parser.parse_args()
    if a.mode=='st':
        result=standalone(read(a.input))
        if a.out:
            if a.out.exists():
                raise ValueError('保留原结果，请改用新输出文件')
            a.out.parent.mkdir(parents=True,exist_ok=True)
            write(a.out,result)
        print(json.dumps(result if not a.out else {k:result[k] for k in ('text','character_count','remaining')},ensure_ascii=False))
        return 0
    if a.out.exists() and any(a.out.iterdir()):
        raise ValueError('为保留原稿，请指定空目录或新的版本目录')
    a.out.mkdir(parents=True,exist_ok=True)
    if a.mode=='prepare':
        p=prepare(a.files,a.out)
        write(a.out/'draft-template.json',skeleton(p))
        result=dict(mode='prepare',summary=p['summary'],issues=p['issues'],
                    next_stage='分析与写作',input_versions=p['sources'])
        write(a.out/'state.json',result)
    else:
        p=read(a.prepared)
        if a.mode=='plan':
            bundles=planning(p,read(a.drafts) if a.drafts else skeleton(p))
            plan_report(p,bundles,a.out)
            result=dict(mode='plan',variants=len(bundles),options_per_variant=4)
            write(a.out/'state.json',result)
        else:
            result=finalize(p,read(a.drafts),a.out)
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result.get('mechanical_passed',True) else 1


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(f'输入或输出错误 · {exc}',file=sys.stderr)
        sys.exit(2)

