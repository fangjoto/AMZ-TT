"""V4 source-preserving coverage reports; the five selected points count once."""
import csv
from tables import norm, words
from keyword_combination import pattern, match

FIELDS=['主标题','亮点','优选五点','长描述','十点全部','问答备选','卖家场景','ST']


def safe(value):
    s='' if value is None else str(value)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s


def priority(authority,fields):
    front='\n'.join(norm(x) for x in fields)
    bag=set(words(front))
    return [dict(id=k['id'],raw=k['raw'],status=match(k['raw'],front,bag),restriction=k['restriction'])
            for k in authority['keywords'] if k['level']==1 and not pattern(k['raw']).search(front)]


def coverage(prep,entries,out):
    if not prep['roots'] and not prep['keywords']:
        return
    with (out/'coverage.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow(['父体SKU','MSKU','来源ID','原词','精准级别','ABA周排名','月搜索量',*FIELDS,
            '正式正文合计','ST词根处理','词根','出现频次','百分比','属性','语境翻译','亮点覆盖','前台覆盖',
            '词根缺口','原行隐藏','AI参与判断','采用或未用原因','来源位置'])
        for d,r,auth in entries:
            def block(strings):
                return '\n'.join(norm(x) for x in strings)
            fields=[norm(d['title']),norm(d['highlights']),block(r['primary']),norm(d['description']),
                block(d['points']),block(q[k] for q in d['qas'] for k in ('question','answer')),
                block(c[k] for c in d['scenarios'] for k in ('title','text')),norm(r['st']['text'])]
            front='\n'.join(fields[:4])
            hbag,bag=set(words(fields[1])),set(words(front))
            st={x['id']:x['phase'] for x in r['st']['adopted']}
            st.update({x['id']:x['reason'] for x in r['st']['excluded']})
            for k in auth['keywords']+auth['roots']:
                raw=k['raw']
                pat=pattern(raw)
                counts=[len(pat.findall(t)) for t in fields]
                total=sum(counts[:4])
                condition=match(raw,front,bag,total)
                why=k['restriction'] or ('已完整使用' if total else '见 ST' if counts[7] else
                    '仅备选稿出现' if any(counts[4:7]) else '词根已齐，原型待补' if condition=='组合覆盖' else '未布置或剩余空间不足')
                if k['ai_reviewed']:
                    why='补判 · '+str(k.get('fact') or '')+' / '+why
                row=[r['parent_sku'],r['msku'],k['id'],raw,k.get('label'),k.get('aba'),k.get('volume'),
                     *counts,total,st.get(k['id']),k.get('root'),k.get('frequency'),k.get('percentage'),
                     k.get('attribute'),k.get('translation'),match(raw,fields[1],hbag,counts[1]),condition,
                     ' '.join(dict.fromkeys(w for w in words(raw) if w not in bag)),'是' if k.get('hidden') else '否',
                     '是' if k['ai_reviewed'] else '否',why,' / '.join(map(str,k['source']))]
                writer.writerow(list(map(safe,row)))

