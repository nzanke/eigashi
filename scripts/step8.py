# Wikidata の上映時間（P2047）を取ってくる
import json, urllib.request, urllib.parse
w = json.load(open('data/wikidata.json'))
q = sorted({v['qid'] for v in w.values() if v.get('qid')})
res = {}
for i in range(0, len(q), 200):
    s = 'SELECT ?i ?d ?u WHERE { VALUES ?i {' + ' '.join('wd:' + x for x in q[i:i+200]) + '} ?i p:P2047/psv:P2047 [wikibase:quantityAmount ?d; wikibase:quantityUnit ?u]. }'
    r = urllib.request.Request('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': s, 'format': 'json'}).encode(), headers={'User-Agent': 'eigashi/1.0 (github.com/nzanke/eigashi)'})
    for b in json.load(urllib.request.urlopen(r, timeout=90))['results']['bindings']:
        qid = b['i']['value'].split('/')[-1]; u = b['u']['value'].split('/')[-1]; d = float(b['d']['value'])
        m = d if u == 'Q7727' else d / 60 if u == 'Q11574' else d * 60 if u == 'Q25235' else None
        if m: res.setdefault(qid, []).append(round(m, 1))
json.dump(res, open('data/wd_minutes.json', 'w'))
print('qid', len(q), '上映時間あり', len(res))
