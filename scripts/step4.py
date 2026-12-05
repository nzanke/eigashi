"""Filmarks の原題を取り、原題・英題・日本語版Wikipediaの記事名で Wikidata と照合し直す。最後に films.json を作る。"""
import csv, json, re, runpy, time, unicodedata, urllib.parse, urllib.request

UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", "replace")

def sparql(q):
    data = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    for t in range(3):
        try:
            req = urllib.request.Request("https://query.wikidata.org/sparql", data=data, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())["results"]["bindings"]
        except Exception as e:
            print("SPARQL 再試行", e); time.sleep(30)
    return []

def norm(s):
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", s or "").lower())

films = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))
wd = json.load(open("data/wikidata.json", encoding="utf-8"))

# 1. Filmarks の原題（全作品。表示にも使う）
import os, sys
orig = json.load(open("data/filmarks_orig.json", encoding="utf-8")) if os.path.exists("data/filmarks_orig.json") else {}
need = [f for f in films if f["fid"] not in orig]
if "--only" in sys.argv: need = need[:int(sys.argv[sys.argv.index("--only") + 1])]
for f in need:
    try:
        b = get(f"https://filmarks.com/movies/{f['fid']}")
        m = re.search(r'p-content-detail__original">([^<]+)<', b)
        if m: orig[f["fid"]] = m.group(1).strip()
    except Exception as e:
        print("Filmarks 取得失敗", f["fid"], e)
    time.sleep(0.7)
json.dump(orig, open("data/filmarks_orig.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("原題が取れた作品:", sum(1 for f in need if f["fid"] in orig), "/", len(need))

# 2. 未照合の作品を、原題（ラベル・別名・題名P1476）と日本語版Wikipediaの記事名で引く
todo = [f for f in films if f["fid"] not in wd and f["fid"] in {x["fid"] for x in need}]
TAIL = """ OPTIONAL { ?item wdt:P577 ?d. BIND(YEAR(?d) AS ?y) }
  OPTIONAL { ?item rdfs:label ?ja FILTER(LANG(?ja)="ja") } OPTIONAL { ?item rdfs:label ?en FILTER(LANG(?en)="en") }
  OPTIONAL { ?item wdt:P1476 ?orig } OPTIONAL { ?item wdt:P10 ?commons } OPTIONAL { ?item wdt:P724 ?ia } OPTIONAL { ?item wdt:P1651 ?yt } }"""
cand = {}
def add(b, key):
    qid = b["item"]["value"].rsplit("/", 1)[1]
    e = cand.setdefault(qid, {"qid": qid, "keys": set(), "years": set(), "ja": "", "en": "", "orig": "", "commons": set(), "ia": set(), "yt": set()})
    e["keys"].add(key)
    if "y" in b: e["years"].add(int(b["y"]["value"]))
    for k in ("ja", "en", "orig"):
        if k in b and not e[k]: e[k] = b[k]["value"]
    for k in ("commons", "ia", "yt"):
        if k in b:
            v = b[k]["value"]
            if k == "commons": v = urllib.parse.unquote(v.rsplit("/", 1)[1])
            e[k].add(v)

o_names = sorted({orig[f["fid"]] for f in todo if f["fid"] in orig})
for i in range(0, len(o_names), 30):
    ch = o_names[i:i+30]
    vals = " ".join(json.dumps(n, ensure_ascii=False) for n in ch)
    q = "SELECT * WHERE { VALUES ?s { " + vals + " } ?item rdfs:label|skos:altLabel ?name. FILTER(STR(?name) = ?s) ?item wdt:P31 ?c." + TAIL
    # 言語タグ付きの比較は重いので、言語ごとに分けて引く
    rows = []
    for lang in ("en", "fr", "de", "it", "ru", "sv", "es"):
        v2 = " ".join(json.dumps(n, ensure_ascii=False) + "@" + lang for n in ch)
        rows += sparql("SELECT * WHERE { VALUES ?name { " + v2 + " } ?item rdfs:label|skos:altLabel ?name. ?item wdt:P31 ?c." + TAIL)
    for b in rows: add(b, norm(b["name"]["value"]))
    print("原題", i, len(rows))

t_names = sorted({x for f in todo for x in (f["title"], re.sub(r"[（(][^)）]*[)）]", "", f["title"]).strip())})
for i in range(0, len(t_names), 30):
    ch = t_names[i:i+30]
    vals = " ".join(json.dumps(x, ensure_ascii=False) + "@ja" for n in ch for x in (n, n + "（映画）", n + " (映画)"))
    rows = sparql("SELECT * WHERE { VALUES ?name { " + vals + " } ?a schema:name ?name; schema:isPartOf <https://ja.wikipedia.org/>; schema:about ?item." + TAIL)
    for b in rows: add(b, norm(re.sub(r"\s*[（(]映画[)）]$", "", b["name"]["value"])))
    print("記事名", i, len(rows))

idx = {}
for e in cand.values():
    for k in e["keys"]: idx.setdefault(k, []).append(e)
new = 0
for f in todo:
    y = int(f["year"]); keys = {norm(f["title"]), norm(re.sub(r"[（(][^)）]*[)）]", "", f["title"]))}
    if f["fid"] in orig: keys.add(norm(orig[f["fid"]]))
    hit = [e for k in keys for e in idx.get(k, []) if e["years"] and any(abs(y - yy) <= 1 for yy in e["years"])]
    if hit:
        e = hit[0]; new += 1
        wd[f["fid"]] = {"qid": e["qid"], "ja": e["ja"], "jw": "", "en": e["en"], "orig": e["orig"], "commons": sorted(e["commons"]),
                        "ia": sorted(e["ia"]), "yt": sorted(e["yt"]), "ambiguous": len({x["qid"] for x in hit}) > 1, "via": "orig"}
json.dump(wd, open("data/wikidata.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"原題で新たに照合: {new} / {len(todo)}、合計 {len(wd)} / {len(films)}、動画あり {sum(1 for e in wd.values() if e['commons'] or e['ia'] or e['yt'])}")
runpy.run_path("scripts/build.py", run_name="__main__")
