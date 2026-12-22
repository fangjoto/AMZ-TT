"""Local checks. Never mark a draft as platform-approved."""
import re
from tables import norm, scan_regex, forbidden_words, hits
from st import generate
from keyword_authority import resolve
from keyword_coverage import priority
from highlights_optimizer import dimensions,check_size,check_quantity

EMOJI = re.compile(r'^[\U0001F000-\U0001FAFF\u2300-\u27ff\u2b00-\u2bff](?:[\uFE0F\uFE0E\U0001F3FB-\U0001F3FF]|\u200d[\U0001F000-\U0001FAFF\u2300-\u27ff\u2b00-\u2bff])*$')
SHORT = re.compile(r'^([^\s【】]+)【([^【】\r\n]+)】(\S[^\r\n]*)$')
DASH = re.compile(r'[-‐‑‒–—―−－]')
TIME = re.compile(r'\b(?:limited time|today only|this week|newest|latest|best seller|while supplies last|better than|unlike (?:other|competitors))\b',re.I)


def short_check(t):
    issues=[]
    m=SHORT.fullmatch(t)
    if not m:
        return ['应为表情紧接【小标题】再紧接正文'],None,None
    icon,title,body=m.groups()
    if not EMOJI.fullmatch(icon):
        issues.append('开头须用单个表情')
    if not (1<=len(title)<=20 and title==title.strip()):
        issues.append('小标题长度或空格不符合要求')
    if not 50<=len(t)<=150:
        issues.append('整条须为 50–150 字符')
    if DASH.search(t) or re.search('[\u3400-\u9fff]',t):
        issues.append('含横线或中文')
    if not body[-1].isalnum():
        issues.append('末尾不得有标点或空格')
    if not re.search(r'[!?,:;.] +\S',body):
        issues.append('正文需要句中标点，不能只靠小数点')
    if TIME.search(t):
        issues.append('核查时效或贬低性表述')
    return issues,icon,title+': '+body


def audit(prep, draft, variant, policy, authority=None):
    errors,warnings,counts=[],[],{}
    title=draft.get('title','')
    hi=draft.get('highlights','')
    desc=draft.get('description','')
    ten=draft.get('points',[])
    main=draft.get('pick',[1,2,3,4,5])
    qa=draft.get('qas',[])
    cases=draft.get('scenarios',[])
    fields={'title':title,'highlights':hi,'description':desc}
    def limit(name,t,cap):
        counts[name]=len(t)
        if not t.strip() or t!=t.strip() or '\n' in t or '\r' in t or len(t)>cap:
            errors.append(f'{name} 缺失、含换行、首尾空格或超过 {cap} 字符')
    limit('title',title,75)
    limit('highlights',hi,125)
    counts['description']=len(desc)
    if not desc.strip() or '\n' in desc or '\r' in desc:
        errors.append('长描述须为非空单段')
    brand=variant.get('brand') or prep['task'].get('品牌') or draft.get('brand','')
    if brand and not norm(title).startswith(norm(brand)+' '):
        errors.append('品牌未置于标题开头')
    if not brand:
        warnings.append('本品品牌未核实')
    core=prep['task'].get('产品名称','')
    if core and not hits(core,title):
        warnings.append('标题未完整保留 P0，需说明长度、语种或冲突原因')
    if len(ten)!=10:
        errors.append('须有 10 条短描述')
    if len(main)!=5 or not all(type(i) is int and 1<=i<=len(ten) for i in main) or len(set(main))!=5:
        errors.append('pick 必须列出五个不同的有效点位')
        main=[]
    plain,icons=[],[]
    for i,t in enumerate(ten,1):
        err,icon,body=short_check(t)
        errors.extend(f'短描述 {i} · {m}' for m in err)
        counts[f'point{i}']=len(t)
        plain.append(body or '')
        if icon:
            icons.append(icon.replace('\ufe0f',''))
        if i in main:
            fields[f'point{i}']=body or t
    if len(set(icons))<2:
        errors.append('不能全用同一表情')
    elif len(set(icons))<len(icons):
        warnings.append('存在重复表情，优先使用不同表情')
    if len(set(map(norm,plain)))!=len(plain):
        errors.append('存在重复描述')
    for i in main:
        limit(f'plain{i}',plain[i-1],150)
        if len(plain[i-1])<50:
            errors.append(f'优选五点第 {i} 条去掉装饰后不足 50 字符')
    if len(qa)!=10:
        errors.append('须有 10 组问答')
    if len({norm(q.get('question')) for q in qa})!=len(qa):
        errors.append('有重复问题')
    for i,q in enumerate(qa,1):
        for k,cap in [('question',100),('answer',250)]:
            limit(f'qa{i}.{k}',q.get(k,''),cap)
        state=q.get('status')
        if state not in ('confirmed','inferred','unconfirmed') or not q.get('source') or not q.get('note'):
            errors.append(f'QA {i} 需状态、来源与核实说明')
    if len(cases)!=5:
        errors.append('须有 5 条卖家场景文案')
    for i,c in enumerate(cases,1):
        limit(f'scene{i}.title',c.get('title',''),50)
        limit(f'scene{i}.text',c.get('text',''),200)
    # Official copy only. Backups and private QA do not consume new-root priority.
    blocked=forbidden_words(prep,brand)|{norm(s) for s in policy.get('forbidden',[])}
    blocked.update(norm(b) for b in policy.get('brands',[]) if norm(b)!=norm(brand))
    target_fields=dict(fields)
    target_fields.update({f'ten{i}':v for i,v in enumerate(ten,1)})
    for i,q in enumerate(qa,1):
        for key in ('question','answer'):
            target_fields[f'qa{i}.{key}']=q.get(key,'')
    for i,c in enumerate(cases,1):
        for key in ('title','text'):
            target_fields[f'scene{i}.{key}']=c.get(key,'')
    scan=scan_regex(blocked)
    # Only an explicitly verified color literal for this row may be treated as a color.
    # The prohibition remains in place everywhere else, including backend terms.
    color=norm(variant.get('attribute_label_raw'))
    is_color=any(a.get('kind')=='color' for a in variant.get('attributes',[]))
    confirmation=draft.get('confirmed_color_source')
    names={norm(b) for b in prep.get('brands',[])+policy.get('brands',[]) if norm(b)}
    exceptions=[]
    allow_color=(is_color and color and isinstance(confirmation,str) and confirmation.strip()
                 and not scan_regex(names).search(color)
                 and not scan_regex(prep.get('forbidden',[])+policy.get('forbidden',[])).search(color))
    for k,t in target_fields.items():
        value=norm(t)
        if allow_color and k in ('title','description') and scan.search(color) and hits(color,t):
            exceptions.append(dict(field=k,literal=color,source=confirmation))
            value=scan_regex([color]).sub(' ',value)
        bad=sorted(set(scan.findall(value)))
        if bad:
            errors.append(f'{k} 命中限制词或品牌 {bad}')
    if prep['task'].get('需插入') and not draft.get('must'):
        errors.append('任务表有需插入内容，请拆解为逐条核验依据')
    for req in draft.get('must',[]):
        if not req.get('fact'):
            errors.append('强制信息缺少事实说明')
        for where,s in [('points','\n'.join(ten)),('description',desc)]:
            phrase=norm(req.get(where))
            if not phrase or phrase not in norm(s):
                errors.append(f'强制信息在 {where} 未匹配所给原文片段')
        if not any(norm(req.get('points')) in norm(plain[i-1]) for i in main):
            warnings.append('强制信息可能不在优选五点中，需复核 pick')
    authority=authority or resolve(prep,variant,draft,policy)
    size,pos=dimensions(prep,draft,policy,variant)
    errors.extend(check_size(size,pos,title,hi))
    errors.extend(check_quantity(prep['task'],variant,title))
    restricted=authority.get('restricted',[])
    hit=scan_regex(restricted).search(norm(hi.replace(size,'',1) if size else hi))
    if hit:
        errors.append('亮点命中排除或未补判词 · '+hit.group(0))
    roots=authority['roots']
    missing=priority(authority,fields.values())
    if missing:
        warnings.append('一级词未连续命中 · '+', '.join(z['raw'] for z in missing))
    if size:
        for location,body in [('第一点',ten[0] if ten else ''),('长描述',desc)]:
            if check_size(size,'highlights','',body):
                warnings.append(location+'请核对尺寸')
    st=generate(roots,fields,blocked|{norm(brand)}|set(restricted),policy.get('limit',250))
    if not st['text']:
        warnings.append('无可用 ST 词根，请检查核准记录和事实')
    elif st['remaining']:
        warnings.append(f"ST 尚余 {st['remaining']} 字符，保留完整且相关的词根")
    counts['st']=st['character_count']
    terms=list(dict.fromkeys([core]+prep['task'].get('指定埋词','').splitlines()+policy.get('priority',[])))
    coverage={}
    for term in (t.strip() for t in terms if t.strip()):
        coverage[term]={k:hits(term,v) for k,v in {**target_fields,'st':st['text']}.items()}
        coverage[term]['primary_count']=sum(coverage[term][k] for k in fields)
    if variant.get('status')=='needs_review':
        warnings.append('变体资料存在冲突或待核实字段')
    return dict(variant_id=variant['variant_id'],parent_sku=variant.get('parent_sku'),
        msku=variant.get('msku'),errors=errors,warnings=warnings,counts=counts,coverage=coverage,
        color_records=exceptions,missing_primary=missing,plain=plain,primary=[plain[i-1] for i in main],st=st,review='需另行人工复核事实和平台字段')

