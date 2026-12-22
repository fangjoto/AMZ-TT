"""Package a local self-contained editor without personal paths or product workbooks."""
from tables import ROOT,norm
import json
from highlights_optimizer import optimize


def render(p,entries,plans,out):
    base=[]
    for rec in p['keywords']+p['roots']:
        base.append([rec['id'],rec['raw'],rec.get('label',''),rec.get('level'),rec.get('aba'),rec.get('volume'),
                     rec.get('frequency'),rec.get('percentage'),rec.get('hidden'),rec.get('attribute','')])
    ref=[]
    data=[]
    variants={v['variant_id']:v for v in p['variants']['variants']}
    for (d,a,auth),plan in zip(entries,plans):
        fields=dict(title=d['title'],highlights=d['highlights'],b=a['primary'],p=d['points'],description=d['description'],
                    st=a['st']['text'],added=a['st']['added'],reused=a['st']['reused'],pos=plan['size_position'],
                    qa=[[q['question'],q['answer'],q['status']] for q in d['qas']],
                    cases=[[q['title'],q['text']] for q in d['scenarios']])
        data.append(fields)
        # Keep every usable ST choice, including the alternatives that lost a packing tie.
        pool=[r for r in a['st']['adopted']+a['st']['excluded']
              if r.get('phase') in ('新增','补足')]
        families={}
        for r in auth['roots']:
            name=norm(r['raw'])
            families.setdefault(r.get('family') or name,[]).append(name)
        slots=[dict(term=r['term'],family=r['family'],level=r['level'],aba=r['aba'],
                    volume=r['volume'],order=r['order']) for r in pool]
        size=plan['dimension']
        other='title' if plan['size_position']=='highlights' else 'highlights'
        options={plan['size_position']:plan['options']}
        if size:
            options[other]=optimize(auth,size,other,d['title'],plan.get('explicit_anchors',()))['options']
        ref.append(dict(parent=a.get('parent_sku') or '',sku=a.get('msku') or '',size=size,limit=a['st']['limit'],
                        color=variants.get(a['variant_id'],{}).get('attribute_label_raw',''),
                        restrictions={r['id']:r['restriction'] for r in auth['keywords']+auth['roots'] if r['restriction']},
                        slots=slots,families={r['family']:families[r['family']] for r in slots},
                        blocked=auth['blocked']+auth.get('restricted',[]),options=options))
    bundle=dict(product=p['task'].get('产品名称','Listing'),catalog=base,ref=ref,initial=data)
    raw=json.dumps(bundle,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    template=(ROOT/'assets'/'editor.html').read_text(encoding='utf-8')
    (out/'Listing.html').write_text(template.replace('@@DATA@@',raw,1),encoding='utf-8')

