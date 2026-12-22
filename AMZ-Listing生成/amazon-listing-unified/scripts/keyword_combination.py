"""Literal, ordered token overlap and contiguous phrase matching."""
from tables import norm, words, scan_regex
from functools import lru_cache


@lru_cache(maxsize=16384)
def tokens(t):
    return tuple(words(t))


@lru_cache(maxsize=16384)
def pattern(t):
    return scan_regex([t])


def overlap(a,b):
    """Shortest merge for compatible, duplicate-free sequences. Reject reversed anchors."""
    a,b=list(a),list(b)
    if len(set(a))!=len(a) or len(set(b))!=len(b):
        return None
    common=[x for x in a if x in b]
    if not common or common!=[x for x in b if x in a]:
        return None
    ans=[]
    i=j=0
    for anchor in common:
        ai,bj=a.index(anchor,i),b.index(anchor,j)
        ans.extend(a[i:ai]+b[j:bj]+[anchor])
        i,j=ai+1,bj+1
    return tuple(ans+a[i:]+b[j:])


def phrases(kw,roots):
    entries=[]
    for r in kw:
        t=tokens(r['raw'])
        if r['eligible'] and len(t)>1 and len(set(t))==len(t) and set(t)<=roots.keys() and norm(r['raw'])==' '.join(t):
            entries.append(r)
    return sorted(entries,key=lambda r:(r['level'],r.get('aba') or float('inf'),
                                      -(r.get('volume') or 0),r['source'][-1]))


def index(kw,roots):
    by_word={}
    for r in roots:
        by_word.setdefault(norm(r['raw']),[]).append(r['id'])
    return [dict(id=k['id'],raw=k['raw'],level=k.get('level'),label=k.get('label'),
                 roots=[dict(token=t,ids=by_word.get(t,[])) for t in tokens(k['raw'])])
            for k in kw]


def match(phrase,field,bag=None,count=None):
    """An exact count must not span fields or bullet boundaries."""
    if count is None:
        count=len(pattern(phrase).findall(field))
    if count:
        return '原型完整覆盖'
    need=set(tokens(phrase))
    shared=need & (set(tokens(field)) if bag is None else bag)
    return '组合覆盖' if need and shared==need else '部分覆盖' if shared else '未覆盖'

