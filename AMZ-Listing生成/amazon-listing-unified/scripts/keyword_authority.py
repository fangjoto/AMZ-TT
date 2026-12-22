"""V4. Source classification and field restrictions are separate decisions."""
from collections import defaultdict
import hashlib
import json
import re
from tables import norm, scan_regex, forbidden_words


def seal(prep):
    payload={k:prep.get(k) for k in ('sources','roots','keywords')}
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def verify(prep):
    if prep.get('version')!=4 or prep.get('authority_sha256')!=seal(prep):
        raise ValueError('关键词来源或分级已变更，请从原表重新 prepare，勿修改 prepared.json')


def forbidden(prep,policy,brand=''):
    return (forbidden_words(prep,brand) |
            {norm(x) for x in policy.get('forbidden',[])+policy.get('brands',[])+[brand] if x})


def infer_families(rows):
    """Regular plurals only when the singular also exists. Preserve original grades."""
    forms={norm(r['raw']) for r in rows if r.get('level') in (1,2,3,4,6)}
    families={}
    for w in forms:
        if w.endswith('ies') and w[:-3]+'y' in forms:
            families[w]=w[:-3]+'y'
        elif w.endswith(('ches','shes','xes','ses','zes')) and w[:-2] in forms:
            families[w]=w[:-2]
        elif w.endswith('s') and not w.endswith(('ss','us','is')) and w[:-1] in forms:
            families[w]=w[:-1]
    return families


def automatic_conflict(item,task,color):
    name=norm(item['raw'])
    attr=norm(item.get('attribute')).split('、')[0]
    if color and ('颜色' in attr or '色系' in attr or '色调' in attr or (attr=='光泽特效' and name=='ab')):
        if not scan_regex([name]).search(color):
            return '当前子体色名不匹配'
    if any(w in attr for w in ['拼写错误','拼写变形','拼写变体','残缺字符']):
        return '原表标注为拼写或字符问题'
    if '英语' in task.get('输出语言','') and ('外文' in attr or '法语' in attr):
        return '原表标注为其他语种，当前输出限定英语'
    req=norm(task.get('需插入',''))
    if re.search(r'只能缝|仅缝|不可熨贴|不能熨贴|sew[ -]on only|not iron[ -]on',req):
        if re.search(r'\b(?:iron|adhesive|glue|hotfix|fusible)\b',name):
            return '与任务表指定固定方式冲突'
    return ''


def resolve(prep,variant,draft,policy):
    """Treat 1–4 as admitted by default. AI review is only possible for grade 6."""
    def merged(k):
        return {**policy.get(k,{}),**draft.get(k,{})}
    reviews,conflicts,families,legacy=map(merged,['review','conflicts','families','approved'])
    lookup={x['id']:x for x in prep['keywords']+prep['roots']}
    for mapping in (reviews,conflicts,families,legacy):
        if set(mapping)-lookup.keys():
            raise ValueError('词条 ID 不在接收清单内')
    for key,reason in reviews.items():
        if lookup[key].get('level')!=6:
            raise ValueError('仅允许 AI 补判未收录项 · '+key)
        if not isinstance(reason,dict) or type(reason.get('use'))!=bool or not str(reason.get('reason') or '').strip():
            raise ValueError('未收录补判须含 use 布尔值及 reason · '+key)
    for k,item in conflicts.items():
        if not isinstance(item,dict) or item.get('kind') not in ('规格','颜色','安装方式','数量','用户明确排除','语言','品牌禁词') or not item.get('source') or not item.get('reason'):
            raise ValueError('冲突必须提供 kind、source 与 reason · '+k)
    for k,item in legacy.items():
        if isinstance(item,dict) and 'level' in item and item['level']!=lookup[k].get('level'):
            raise ValueError('不能借 approved 重写等级 · '+k)
    color=norm(variant.get('attribute_label_raw')) if any(
        x.get('kind')=='color' for x in variant.get('attributes',[])) else ''
    blocked=forbidden(prep,policy,variant.get('brand') or prep['task'].get('品牌',''))
    scan=scan_regex(blocked)
    levels=defaultdict(set)
    for k,r in lookup.items():
        if r.get('level'):
            levels[k[0],norm(r['raw'])].add(r['level'])
    aliases=infer_families(prep['roots'])
    ans=[]
    for k,orig in lookup.items():
        r=dict(orig)
        level=r.get('level')
        w=norm(r['raw'])
        user=level in (1,2,3,4)
        review=reviews.get(k,{})
        why=''
        if len(levels[k[0],w])>1:
            why='原表同词等级冲突，保留所有来源'
        elif level==5:
            why='用户标注不相关'
        elif level==6 and not review.get('use'):
            why=review.get('reason','未收录，未补判')
        elif not user and level!=6:
            why='空白或其他原始标签，保留未分级'
        elif scan.search(w):
            why='品牌或限制词'
        elif k in conflicts:
            why=conflicts[k]['source']+' · '+conflicts[k]['reason']
        else:
            why=automatic_conflict(r,prep['task'],color)
        if not why and k.startswith('R') and not all(c.isalnum() or c==' ' for c in w):
            why='带标点的原始词根保持记录，不拆写'
        r.update(eligible=not why,restriction=why,ai_reviewed=bool(review),
                 fact=('原表分级 · '+str(r.get('label') or level)) if user else review.get('reason'),
                 excluded=bool(why))
        old=legacy.get(k)
        family=families.get(k) or (old.get('family') if isinstance(old,dict) else None) or aliases.get(w)
        if family:
            r['family']=norm(family)
        ans.append(r)
    # Keep restrictions on whole phrases local to keyword packing. Do not prohibit
    # necessary factual language in a sentence merely because it was not targeted.
    restricted={norm(x['raw']) for x in ans if x['level'] in (5,6) and not x['eligible']}
    restricted.update(norm(x['raw']) for x in ans if x['id'] in conflicts)
    restricted.update(norm(x['raw']) for x in ans if x.get('level') in (1,2,3,4)
                      and x['restriction'].startswith(('与任务表','当前子体','原表标注')))
    restricted.difference_update(norm(x['raw']) for x in ans if x['eligible'])
    restricted.difference_update(norm(x) for x in prep['task'].get('指定埋词','').splitlines())
    return dict(keywords=[x for x in ans if x['id'].startswith('K')],
                roots=[x for x in ans if x['id'].startswith('R')],blocked=sorted(blocked),
                restricted=sorted(restricted))


def standalone_roots(roots):
    result=[]
    aliases=infer_families(roots)
    for x in roots:
        item=dict(x)
        item.setdefault('family',aliases.get(norm(x['raw'])))
        if item.get('level') in (1,2,3,4):
            item['fact']='用户原始分级'
        result.append(item)
    return result

