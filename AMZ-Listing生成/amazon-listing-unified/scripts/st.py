"""Two-pass backend search terms. Character budget includes spaces."""
import hashlib
import json
from collections import defaultdict
from tables import forbidden_words, norm, scan_regex


def pack(ordered, capacity, components):
    # Each item costs its length plus one separator. The first separator is virtual.
    # Among equal fills prefer the earliest differing candidate, using a bit mask.
    if capacity <= 0 or not ordered:
        return []
    # Treat forms of a single root as mutually exclusive choices. Track only
    # components shared by different groups, to keep single-root catalogs cheap.
    by_family=defaultdict(list)
    for i,rec in enumerate(ordered):
        if len(rec['term'])+1>capacity:
            continue
        siblings=by_family[rec['family']]
        # A longer lower-tier spelling must not displace a precise original.
        if not siblings or siblings[0][1]['level']==rec['level']:
            siblings.append((i,rec))
    last={}
    conflicts=set()
    for j,family in enumerate(by_family.values()):
        for _,rec in family:
            for key in components(rec):
                if key in last and last[key]!=j:
                    conflicts.add(key)
                last[key]=j
    bits={k:1<<n for n,k in enumerate(sorted(conflicts))}
    dp={(0,0):0}
    for j,family in enumerate(by_family.values()):
        nxt={}
        keep=sum(b for k,b in bits.items() if last[k]>j)
        choices=[(len(r['term'])+1, 1<<(len(ordered)-1-i),
                  sum(bits.get(k,0) for k in components(r))) for i,r in family]
        for (size,seen),picked in dp.items():
            state=(size,seen & keep)
            nxt[state]=max(nxt.get(state,0),picked)
            for cost,bit,used in choices:
                if size+cost<=capacity and not seen & used:
                    state=(size+cost,(seen | used) & keep)
                    nxt[state]=max(nxt.get(state,0),picked | bit)
        # Bound memory for large catalogs of interlocking multiword phrases.
        if len(nxt)>16384:
            nxt=dict(sorted(nxt.items(),key=lambda item:item[1],reverse=True)[:16384])
        dp=nxt
    mask = dp[max(dp)]
    return [r for i,r in enumerate(ordered) if mask & (1 << (len(ordered)-i-1))]


def generate(roots, fields, blocked, limit=250):
    if type(limit) is not int or not 1 <= limit <= 250:
        raise ValueError('ST 字符上限应为 1 到 250 的整数')
    if not isinstance(fields,dict) or not all(isinstance(s,str) for s in fields.values()):
        raise ValueError('fields 应为原文字段名到字符串的映射')
    forbid = scan_regex(blocked)
    source_fields = {k:norm(v) for k,v in fields.items() if v.strip()}
    pool, dropped, families, grades = [], [], defaultdict(set), defaultdict(set)
    for r in roots:
        w=norm(r.get('raw'))
        if r.get('level') in (1,2,3,4,5,6):
            grades[w].add(r['level'])
        family = norm(r.get('family')) or w
        if w:
            families[family].add(w)
    for i,r in enumerate(roots):
        w=norm(r.get('raw'))
        g=r.get('level')
        f=norm(r.get('family')) or w
        rec=dict(id=r.get('id',i+1),term=w,level=g,source=r.get('source'),fact=r.get('fact'),
                 family=f,order=i,aba=r.get('aba'),volume=r.get('volume'))
        reason=None
        if not w or any(not c.isalnum() and c!=' ' for c in w):
            reason='空值或带标点，不能拆写'
        elif forbid.search(w):
            reason='品牌或限制词'
        elif len(grades[w])>1:
            reason='等级冲突'
        elif g==5:
            reason='不相关'
        elif g not in (1,2,3,4,6) or type(g) is not int:
            reason='缺少已核对的词根等级'
        elif r.get('restriction'):
            reason=r['restriction']
        elif r.get('excluded') or not isinstance(rec['fact'],str) or not rec['fact'].strip():
            reason='未提供适用事实或已排除'
        elif len(set(w.split()))<len(w.split()):
            reason='词根内部重复'
        if reason:
            dropped.append(dict(rec,reason=reason))
            continue
        found = scan_regex(families[f])
        rec['seen_in']=[k for k,t in source_fields.items() if found.search(t)]
        rec['phase']='补足' if rec['seen_in'] else '新增'
        pool.append(rec)
    def metric(x,default):
        return x if type(x) in (float,int) and x>=0 else default
    pool.sort(key=lambda r:(bool(r['seen_in']),r['level'],metric(r['aba'] or None,float('inf')),
                            -metric(r['volume'],-1),r['order']))
    positions={r['order']:i for i,r in enumerate(pool)}
    aliases={w:f for f,group in families.items() for w in group if f!=w}
    def components(a):
        return {a['family'], *[aliases.get(w,w) for w in a['term'].split()]}
    rejected=set()
    while True:
        selected=[]
        groups=set()
        remaining=limit+1
        for phase in ('新增','补足'):
            pending=[r for r in pool if r['phase']==phase and r['term'] not in rejected]
            while pending:
                options=[]
                unique=set()
                for a in pending:
                    if a['term'] not in unique and not groups.intersection(components(a)):
                        options.append(a)
                        unique.add(a['term'])
                picked=pack(options,remaining,components)
                if not picked:
                    break
                for a in picked:
                    if not groups.intersection(components(a)):
                        selected.append(a)
                        remaining-=len(a['term'])+1
                        groups.update(components(a))
                pending=options
        selected.sort(key=lambda r:positions[r['order']])
        text=' '.join(x['term'] for x in selected)
        hit=forbid.search(text)
        if not hit:
            break
        # A phrase exclusion could span adjacent roots. Drop the lower-priority
        # contributor and rerun both passes, so its slot can still be filled.
        pos=0
        for a in selected:
            pos+=len(a['term'])+1
            if pos>hit.end():
                rejected.add(a['term'])
                break
    used=set(text.split())
    done={r['order'] for r in selected+dropped}
    for r in pool:
        if r['order'] not in done:
            collision=groups.intersection(components(r))
            why='相邻词根组成禁词' if r['term'] in rejected else 'ST 内词根或词形重复' if collision else '空间不足'
            dropped.append(dict(r,reason=why))
    assert len(text)<=limit and len(text.split())==len(used)
    return dict(text=text,character_count=len(text),limit=limit,remaining=limit-len(text),
                added=[r['term'] for r in selected if not r['seen_in']],
                reused=[r['term'] for r in selected if r['seen_in']],
                adopted=selected,excluded=dropped,coverage_scope=list(source_fields),
                input_snapshot=hashlib.sha256(json.dumps(fields,ensure_ascii=False,sort_keys=True).encode()).hexdigest())


def standalone(request):
    from keyword_authority import standalone_roots
    return generate(standalone_roots(request['roots']),request.get('fields',{}),forbidden_words(request),request.get('limit',250))

