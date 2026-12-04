"""Wikidata から動画リンクを取り、国会図書館のページ検索の指定方法を確かめる。"""
import csv, json, urllib.parse, urllib.request

UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}

def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def sparql(q):
    return json.loads(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q), 120))["results"]["bindings"]

films = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))
fids = [f["fid"] for f in films]

# 1. Filmarks ID (P13904) で一致する Wikidata 項目
out = {}
for i in range(0, len(fids), 100):
    vals = " ".join(f'"{x}"' for x in fids[i:i+100])
    q = f'''SELECT ?fid ?item ?ja ?en ?orig ?commons ?ia ?yt WHERE {{
      VALUES ?fid {{ {vals} }} ?item wdt:P13904 ?fid.
      OPTIONAL {{ ?item rdfs:label ?ja FILTER(LANG(?ja)="ja") }}
      OPTIONAL {{ ?item rdfs:label ?en FILTER(LANG(?en)="en") }}
      OPTIONAL {{ ?item wdt:P1476 ?orig }}
      OPTIONAL {{ ?item wdt:P10 ?commons }}
      OPTIONAL {{ ?item wdt:P724 ?ia }}
      OPTIONAL {{ ?item wdt:P1651 ?yt }} }}'''
    for b in sparql(q):
        fid = b["fid"]["value"]
        e = out.setdefault(fid, {"qid": b["item"]["value"].rsplit("/", 1)[1], "ja": "", "en": "", "orig": "", "commons": [], "ia": [], "yt": []})
        for k in ("ja", "en", "orig"):
            if k in b and not e[k]: e[k] = b[k]["value"]
        for k in ("commons", "ia", "yt"):
            if k in b:
                v = b[k]["value"]
                if k == "commons": v = urllib.parse.unquote(v.rsplit("/", 1)[1])
                if v not in e[k]: e[k].append(v)
json.dump(out, open("data/wikidata.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
n_vid = sum(1 for e in out.values() if e["commons"] or e["ia"] or e["yt"])
print(f"Filmarks ID で一致: {len(out)} / {len(fids)}、うち動画あり: {n_vid}")

# 2. 国会図書館 次世代デジタルライブラリーのページ検索の指定方法
kw = urllib.parse.quote("月世界旅行")
for u in [f"https://lab.ndl.go.jp/dl/api/page/search?keyword={kw}",
          f"https://lab.ndl.go.jp/dl/api/page/search?q={kw}",
          f"https://lab.ndl.go.jp/dl/api/page/search?keyword={kw}&from=0&size=3",
          f"https://lab.ndl.go.jp/dl/api/book/search?keyword={kw}&size=2&f-fulltext=1"]:
    try:
        b = get(u)
        print("==OK", u, "\n", b[:1500], "\n")
    except Exception as e:
        print("==ERR", u, e)
try:
    j = json.loads(get(f"https://lab.ndl.go.jp/dl/api/book/search?keyword={kw}&size=1"))
    print("book keys:", list(j.keys()), "hit:", j.get("hit"))
    print("item keys:", list(j["list"][0].keys()))
    print("highlights:", json.dumps(j["list"][0].get("highlights"), ensure_ascii=False)[:800])
except Exception as e:
    print("book detail ERR", e)
