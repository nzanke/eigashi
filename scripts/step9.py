# 米国議会図書館 National Screening Room の作品一覧を取る（loc.gov の JSON API）
import json, sys, time, urllib.request
TEST = '--test' in sys.argv
out, sp = [], 1
while True:
    u = f'https://www.loc.gov/collections/national-screening-room/?fo=json&c=100&sp={sp}&at=results,pagination'
    r = urllib.request.Request(u, headers={'User-Agent': 'eigashi/1.0 (github.com/nzanke/eigashi)'})
    j = json.load(urllib.request.urlopen(r, timeout=60))
    for x in j.get('results', []):
        out.append({'t': x.get('title'), 'd': x.get('date'), 'u': x.get('id') or x.get('url'), 'alt': x.get('other_title') or [], 'who': (x.get('contributor') or [])[:3]})
    print(sp, len(out), j['pagination'].get('of'))
    if TEST or not j['pagination'].get('next'): break
    sp += 1; time.sleep(1)
json.dump(out, open('data/nsr.json', 'w'), ensure_ascii=False, indent=0)
print('件数', len(out)); print(out[:3])
