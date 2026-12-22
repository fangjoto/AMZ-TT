"""Produce four bounded proposals from ranked roots and actual query sequences."""
import re
from math import inf
from tables import norm, scan_regex
from keyword_combination import tokens, overlap, phrases, pattern

NUM=r'(?:(?:\d+[ -])?\d+/\d+|\d+(?:[.,]\d+)?)'
UNIT=r'(?:inches|inch|in|["″]|cm|mm|ft|yd|yards?|feet|m|英寸|厘米|毫米|英尺|米|码)'
SEP=r'\s*-?\s*'
MEASURE=re.compile(rf'(?<![\d./]){NUM}{SEP}{UNIT}?(?:\s*[x×*]\s*{NUM}{SEP}{UNIT}?)+(?![a-z0-9])|(?<![\d./]){NUM}{SEP}{UNIT}(?![a-z])',re.I)
UNITS={'英寸':'in','inches':'in','inch':'in','"':'in','″':'in','厘米':'cm','毫米':'mm','英尺':'ft','米':'m','码':'yd','yard':'yd','yards':'yd','feet':'ft'}
NAMES={'A':'一级覆盖','B':'完整原型','C':'高频词根','D':'综合覆盖'}


def dimension(value):
    m=MEASURE.search(str(value))
    if not m:
        return ''
    parts=re.split(r'\s*[x×*]\s*',m.group(0),flags=re.I)
    ns=[re.match(NUM,x.strip()).group(0) for x in parts]
    units=[re.sub('^'+NUM,'',x.strip()).strip(' -').lower() for x in parts]
    units=[UNITS.get(u,u) for u in units]
    unique={u for u in units if u}
    if len(unique)==1:
        return ' x '.join(ns)+' '+next(iter(unique))
    return ' x '.join((n+' '+u).rstrip() for n,u in zip(ns,units))


def dimensions(prep,draft,policy,variant=None):
    t=prep['task']
    attrs=(variant or {}).get('attributes',[])
    sizes=[dimension(a.get('display','')) for a in attrs if a.get('kind') in ('size','length')]
    sizes=[a for a in sizes if a]
    size=draft.get('dimension') or (sizes[0] if len(sizes)==1 else '') or policy.get('dimension') or dimension(t.get('尺寸',''))
    pos=draft.get('size_position') or policy.get('size_position') or t.get('尺寸位置') or t.get('尺寸放置位置') or 'highlights'
    pos={'标题':'title','主标题':'title','亮点':'highlights','商品亮点':'highlights','item highlights':'highlights'}.get(norm(pos),norm(pos))
    if pos not in ('title','highlights'):
        raise ValueError('尺寸位置只能为 title 或 highlights')
    return size.strip(),pos


def check_size(size,pos,title,hi):
    if not size:
        return []
    def occurrences(text):
        if not dimension(size):
            return len(pattern(size).findall(norm(text)))
        return sum(norm(dimension(m.group(0)))==norm(dimension(size)) for m in MEASURE.finditer(text))
    yes,no=(hi,title) if pos=='highlights' else (title,hi)
    return ([] if occurrences(yes)==1 and not occurrences(no) else ['尺寸位置错误或重复 · '+size+' → '+pos])


COUNT=re.compile(r'(?<![\d./])(\d+)\s*[- ]?\s*(?:pcs?|pieces?|count|packs?|件|片|个)(?![a-z])|(?:pack|set)\s+of\s+(\d+)\b',re.I)


def check_quantity(task,variant,title):
    def nums(text):
        return {int(a or b) for a,b in COUNT.findall(str(text))}
    requested=set()
    for attr in variant.get('attributes',[]):
        if attr.get('kind')=='quantity' and str(attr.get('unit','')).lower() in ('片','件','个','pc','pcs','piece','pieces','count','pack'):
            n=attr.get('value')
            if n is not None and str(n).replace('.','',1).isdigit() and float(n).is_integer():
                requested.add(int(float(n)))
    raw=str(task.get('数量') or task.get('件数') or '').strip()
    if not requested:
        requested=({int(raw)} if raw.isdigit() else nums(raw)) or nums(task.get('尺寸',''))
    if len(requested)==1 and nums(title)!=requested:
        return ['标题件数遗漏或不匹配 · '+str(next(iter(requested)))]
    return []


def number(x):
    try:
        v=str(x).strip()
        return float(v.rstrip('%'))/(100 if v.endswith('%') else 1)
    except ValueError:
        return 0


def order(r):
    return (r['level'],-(r.get('frequency') or 0),-number(r.get('percentage')),r['source'][-1])


def choose_anchor(pool,explicit):
    by_id={r['id']:r for r in pool}
    if explicit and any(k not in by_id for k in explicit):
        raise ValueError('组合锚点必须是词库中的可用完整关键词，并具有对应词根')
    if not pool:
        return (),[]
    if explicit:
        choices=[by_id[k] for k in explicit]
    else:
        first=min(pool,key=lambda r:(r['level'],-len(tokens(r['raw'])),r.get('aba') or inf,-(r.get('volume') or 0)))
        choices=[first]+[k for k in pool if k['level']==first['level'] and k!=first]
    merged=tokens(choices[0]['raw'])
    ids=[choices[0]['id']]
    for k in choices[1:]:
        seq=tokens(k['raw'])
        result=overlap(merged,seq)
        if explicit and not result:
            raise ValueError('词序冲突或无共同词根，请分别使用')
        if result and len(result)>len(merged):
            if not explicit:
                joined=' '.join(result)
                if not pattern(' '.join(merged)).search(joined):
                    continue
                if len(set(seq)&set(merged))<2 and not pattern(' '.join(seq)).search(joined):
                    continue
            merged=result
            ids.append(k['id'])
    return merged,ids


def optimize(authority,size='',position='highlights',title='',anchors=(),limit=125):
    if not 1<=limit<=125:
        raise ValueError('亮点长度必须在 1 到 125 之间')
    prefix=size if position=='highlights' else ''
    if len(prefix)>limit:
        raise ValueError('尺寸本身超出亮点长度')
    roots={}
    for r in sorted((x for x in authority['roots'] if x['eligible']),key=order):
        w=norm(r['raw'])
        if len(tokens(w))==1 and w==tokens(w)[0]:
            roots.setdefault(w,r)
    pool=phrases(authority['keywords'],roots)
    anchor,ids=choose_anchor(pool,anchors)
    ban=scan_regex(authority['blocked']+authority.get('restricted',[]))
    prefix_tokens=set(tokens(prefix))
    freq=lambda w: (roots[w].get('frequency') or 0) + number(roots[w].get('percentage'))
    total=sum(map(freq,roots)) or 1
    family=lambda w: roots[w].get('family') or w
    tier={g:{family(w) for w in roots if roots[w]['level']==g} for g in (1,2)}
    exact={k['id']:1/k['level'] for k in pool}
    available=sum(exact.values()) or 1
    fresh={family(w) for w in roots}-{family(w) for w in tokens(title) if w in roots}
    candidates=[]
    for mode in NAMES:
        picked=[]
        groups=[]
        text=prefix
        def add(group,origins=()):
            nonlocal text
            if not group or set(group)&(set(picked)|prefix_tokens):
                return False
            # Keep plurals when part of an actual phrase, never pad with free inflections.
            if not origins and any(family(w) in {family(p) for p in picked} for w in group):
                return False
            joined=' '.join(filter(None,[text,' '.join(group)]))
            if len(joined)>limit or ban.search(norm(' '.join(picked+list(group)))):
                return False
            text=joined
            picked.extend(group)
            groups.append({'text':' '.join(group),'keyword_ids':list(origins),'root_ids':[roots[w]['id'] for w in group]})
            return True
        if anchor:
            if not add(anchor,ids) and anchors:
                raise ValueError('指定合并结果超长或包含限制词')
        if mode=='A':
            for w in roots:
                if roots[w]['level']==1:
                    add([w])
        if mode in ('B','D','A'):
            for k in pool:
                if mode=='D' and len(tokens(k['raw']))<3:
                    continue
                add(tokens(k['raw']),[k['id']])
        pending=[]
        seen={family(w) for w in picked}
        for w in roots:
            if family(w) not in seen and w not in prefix_tokens:
                pending.append(w)
                seen.add(family(w))
        if mode=='C':
            pending.sort(key=lambda w:(-freq(w),order(roots[w])))
        if mode=='D':
            # 0/1 choice over leftover characters. Weight grade, frequency, then fill.
            capacity=limit-len(text)+(not text)
            best={0:(0,())}
            for w in pending:
                weight=1000/(roots[w]['level']**2)+freq(w)+int(family(w) in fresh)
                for cost,(v,parts) in list(best.items()):
                    n=cost+len(w)+1
                    if n<=capacity and (n not in best or v+weight>best[n][0]):
                        best[n]=(v+weight,parts+(w,))
            selected=max(best.items(),key=lambda x:(x[1][0],x[0]))[1][1]
            pending=list(selected)+[w for w in pending if w not in selected]
        for w in pending:
            add([w])
        full=[k['id'] for k in pool if pattern(k['raw']).search(norm(text))]
        unique={family(w) for w in picked}
        scores=[len(unique & tier[g])/len(tier[g]) if tier[g] else 0 for g in (1,2)]
        scores += [sum(exact[k] for k in full)/available,sum(map(freq,picked))/total,
                   len(unique&fresh)/(len(fresh) or 1),len(text)/limit]
        weighted=[round(x*weight,4) for x,weight in zip(scores,(35,20,20,15,5,5))]
        candidates.append(dict(mode=mode,name=NAMES[mode],text=text,characters=len(text),remaining=limit-len(text),
                          groups=groups,roots=picked,exact_ids=full,components=weighted,score=round(sum(weighted),4)))
    winner=max(candidates,key=lambda x:(x['score'],x['characters'],x['mode']=='D'))
    return dict(dimension=size,size_position=position,anchor=' '.join(anchor),anchor_ids=ids,
                winner=winner['mode'],text=winner['text'],options=candidates)

