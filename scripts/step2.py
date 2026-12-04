"""Wikidata の日本語名・日本語版Wikipediaの記事名と製作年で341本を照合し、動画リンクを集める。"""
import csv, json, re, time, unicodedata, urllib.parse, urllib.request

UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}

def get(url, timeout=180):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def sparql(q):
    for t in range(3):
        try:
            return json.loads(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q)))["results"]["bindings"]
        except Exception as e:
            print("SPARQL 再試行", e); time.sleep(10)
    return []

def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"[\s・･\-‐－―ー〜~、。,.!！?？「」『』\"'：:]", "", s)
    return s

def variants(s):
    s = re.sub(r"\s*[（(](\d{4}年?の?)?映画[)）]$", "", s or "")
    out = {norm(s)}
    base = re.sub(r"[（(][^)）]*[)）]", "", s)
    out.add(norm(base))
    for m in re.findall(r"[（(]([^)）]*)[)）]", s):
        out.add(norm(m))
    return {v for v in out if len(v) >= 2}

films = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))

# 年代ごとに分けて取得（タイムアウト対策）
cands = {}
CLS = "wd:Q11424 wd:Q24862 wd:Q202866 wd:Q226730 wd:Q93204 wd:Q24869 wd:Q17517379 wd:Q1257444"
for y0 in range(1888, 1947, 4):
    q = f'''SELECT ?item ?ja ?jw ?alias ?en ?orig ?y ?dir ?commons ?ia ?yt WHERE {{
      VALUES ?cls {{ {CLS} }} ?item wdt:P31 ?cls; wdt:P577 ?d. BIND(YEAR(?d) AS ?y)
      FILTER(?y >= {y0} && ?y < {y0+4})
      OPTIONAL {{ ?item rdfs:label ?ja FILTER(LANG(?ja)="ja") }}
      OPTIONAL {{ ?jwp schema:about ?item; schema:isPartOf <https://ja.wikipedia.org/>; schema:name ?jw }}
      FILTER(BOUND(?ja) || BOUND(?jw))
      OPTIONAL {{ ?item skos:altLabel ?alias FILTER(LANG(?alias)="ja") }}
      OPTIONAL {{ ?item rdfs:label ?en FILTER(LANG(?en)="en") }}
      OPTIONAL {{ ?item wdt:P1476 ?orig }}
      OPTIONAL {{ ?item wdt:P57 ?dd. ?dd rdfs:label ?dir FILTER(LANG(?dir)="ja") }}
      OPTIONAL {{ ?item wdt:P10 ?commons }} OPTIONAL {{ ?item wdt:P724 ?ia }} OPTIONAL {{ ?item wdt:P1651 ?yt }} }}'''
    rows = sparql(q)
    for b in rows:
        qid = b["item"]["value"].rsplit("/", 1)[1]
        e = cands.setdefault(qid, {"qid": qid, "years": set(), "names": set(), "ja": "", "jw": "", "en": "", "orig": "", "dir": set(), "commons": set(), "ia": set(), "yt": set()})
        e["years"].add(int(b["y"]["value"]))
        for k in ("ja", "jw", "en", "orig"):
            if k in b and not e[k]: e[k] = b[k]["value"]
        for k in ("ja", "jw", "alias"):
            if k in b: e["names"] |= variants(b[k]["value"])
        if "dir" in b: e["dir"].add(b["dir"]["value"])
        for k in ("commons", "ia", "yt"):
            if k in b:
                v = b[k]["value"]
                if k == "commons": v = urllib.parse.unquote(v.rsplit("/", 1)[1])
                e[k].add(v)
    print(y0, len(rows), "行、累計候補", len(cands))
    time.sleep(2)

index = {}
for e in cands.values():
    for n in e["names"]:
        index.setdefault(n, []).append(e)

res, unmatched = {}, []
for f in films:
    y = int(f["year"]); hit = []
    for v in variants(f["title"]):
        for e in index.get(v, []):
            if any(abs(y - yy) <= 2 for yy in e["years"]) and e not in hit:
                hit.append(e)
    if len(hit) > 1:  # 監督名でしぼる
        dn = norm(f["director"].split("／")[0])
        h2 = [e for e in hit if any(norm(d) == dn for d in e["dir"])]
        hit = h2 or hit
    if hit:
        e = hit[0]
        res[f["fid"]] = {"qid": e["qid"], "ja": e["ja"] or e["jw"], "jw": e["jw"], "en": e["en"], "orig": e["orig"],
                         "commons": sorted(e["commons"]), "ia": sorted(e["ia"]), "yt": sorted(e["yt"]), "ambiguous": len(hit) > 1}
    else:
        unmatched.append(f"{f['year']} {f['title']} / {f['director']}")
json.dump(res, open("data/wikidata.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
open("data/wikidata_unmatched.txt", "w", encoding="utf-8").write("\n".join(unmatched))
nv = sum(1 for e in res.values() if e["commons"] or e["ia"] or e["yt"])
print(f"照合できた作品: {len(res)} / {len(films)}、うち動画リンクあり: {nv}、候補が複数: {sum(e['ambiguous'] for e in res.values())}")

# Filmarks の作品ページに原題の情報があるか
b = get("https://filmarks.com/movies/59966")
for pat in ["Pauvre", "Pierrot", "英題", "原題", "og:title"]:
    i = b.find(pat)
    print(pat, "->", re.sub(r"\s+", " ", b[max(0, i-150):i+250]) if i >= 0 else "なし")
