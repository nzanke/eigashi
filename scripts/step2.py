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
            print("SPARQL 再試行", e); time.sleep(30)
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

import os, sys
ALL = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))
OLD = json.load(open("data/wikidata.json", encoding="utf-8")) if os.path.exists("data/wikidata.json") else {}
DONE = set(json.load(open("data/step2_done.json"))) if os.path.exists("data/step2_done.json") else set(OLD)
films = [f for f in ALL if f["fid"] not in DONE]
if "--only" in sys.argv: films = films[:int(sys.argv[sys.argv.index("--only") + 1])]
print("照合する作品", len(films))

# 作品名（日本語のラベル・別名・日本語版Wikipediaの記事名）を直接指定して引く
names = {}
for f in films:
    raw = f["title"]
    for v in {raw, re.sub(r"[（(][^)）]*[)）]", "", raw).strip(), *re.findall(r"[（(]([^)）]*)[)）]", raw)}:
        if len(v) >= 1: names[v] = 1
names = list(names)
cands = {}
def add(b):
    qid = b["item"]["value"].rsplit("/", 1)[1]
    e = cands.setdefault(qid, {"qid": qid, "years": set(), "names": set(), "ja": "", "jw": "", "en": "", "orig": "", "dir": set(), "commons": set(), "ia": set(), "yt": set()})
    if "y" in b: e["years"].add(int(b["y"]["value"]))
    e["names"] |= variants(b["name"]["value"])
    for k in ("ja", "en", "orig"):
        if k in b and not e[k]: e[k] = b[k]["value"]
    if "dir" in b: e["dir"].add(b["dir"]["value"])
    for k in ("commons", "ia", "yt"):
        if k in b:
            v = b[k]["value"]
            if k == "commons": v = urllib.parse.unquote(v.rsplit("/", 1)[1])
            e[k].add(v)
TAIL = """ OPTIONAL { ?item wdt:P577 ?d. BIND(YEAR(?d) AS ?y) }
      OPTIONAL { ?item rdfs:label ?ja FILTER(LANG(?ja)="ja") }
      OPTIONAL { ?item rdfs:label ?en FILTER(LANG(?en)="en") }
      OPTIONAL { ?item wdt:P1476 ?orig }
      OPTIONAL { ?item wdt:P57 ?dd. ?dd rdfs:label ?dir FILTER(LANG(?dir)="ja") }
      OPTIONAL { ?item wdt:P10 ?commons } OPTIONAL { ?item wdt:P724 ?ia } OPTIONAL { ?item wdt:P1651 ?yt } }"""
for i in range(0, len(names), 40):
    chunk = names[i:i+40]
    vals = " ".join(json.dumps(n, ensure_ascii=False) + "@ja" for n in chunk)
    q1 = "SELECT * WHERE { VALUES ?name { " + vals + " } ?item rdfs:label|skos:altLabel ?name. ?item wdt:P31 ?c." + TAIL
    rows = sparql(q1)
    for b in rows: add(b)
    for n in chunk:   # 日本語版Wikipediaの記事名（「（映画）」付きも）
        pass
    vals2 = " ".join(json.dumps(x, ensure_ascii=False) + "@ja" for n in chunk for x in (n, n + "（映画）", n + " (映画)"))
    q2 = "SELECT * WHERE { VALUES ?name { " + vals2 + " } ?a schema:name ?name; schema:isPartOf <https://ja.wikipedia.org/>; schema:about ?item." + TAIL
    rows2 = sparql(q2)
    for b in rows2: add(b)
    print(i, len(rows), len(rows2), "候補", len(cands))
    time.sleep(4)

index = {}
for e in cands.values():
    for n in e["names"]:
        index.setdefault(n, []).append(e)

res, unmatched = dict(OLD), []
for f in films:
    y = int(f["year"]); hit = []
    for v in variants(f["title"]):
        for e in index.get(v, []):
            if (not e["years"] or any(abs(y - yy) <= 2 for yy in e["years"])) and e not in hit:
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
json.dump(sorted(DONE | {f["fid"] for f in films}), open("data/step2_done.json", "w"))
new = [f for f in films if f["fid"] in res]
open("data/wikidata_unmatched.txt", "w", encoding="utf-8").write("\n".join(unmatched))
nv = sum(1 for e in res.values() if e["commons"] or e["ia"] or e["yt"])
print(f"今回の照合: {len(new)} / {len(films)}、全体 {len(res)}、うち動画リンクあり: {nv}、候補が複数: {sum(e['ambiguous'] for e in res.values())}")

