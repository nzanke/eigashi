"""国立国会図書館「次世代デジタルライブラリー」の全文検索で、作品名が出てくる本のコマを集める。"""
import csv, json, re, time, unicodedata, urllib.parse, urllib.request

UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}
API = "https://lab.ndl.go.jp/dl/api/book/search"

def get(url):
    for t in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            print("再試行", e); time.sleep(5)
    return None

def plain(s):
    return re.sub(r"<[^>]+>", "", unicodedata.normalize("NFKC", s or "")).replace("&#x2F;", "/")

films = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))
wd = json.load(open("data/wikidata.json", encoding="utf-8"))
out = {}
for i, f in enumerate(films):
    title = re.sub(r"[（(][^)）]*[)）]", "", f["title"]).strip()
    names = [title]
    ja = (wd.get(f["fid"]) or {}).get("ja", "")
    ja = re.sub(r"\s*[（(][^)）]*[)）]$", "", ja)
    if ja and ja != title: names.append(ja)
    sur = (f["director"].split("／")[0].split("・")[-1] if f["director"] else "")
    hits = {}
    for nm in names:
        kw = nm if len(nm) >= 5 or not sur else f"{nm} {sur}"
        j = get(f"{API}?keyword={urllib.parse.quote(kw)}&size=30")
        if not j: continue
        for b in j.get("list", []):
            hl = [plain(h) for h in (b.get("highlights") or [])]
            koma = None
            for h in hl:
                m = re.search(r"\((\d{4,})\.jp2\)", h)
                if m: koma = int(m.group(1)); break
            if b["id"] in hits: continue
            hits[b["id"]] = {"pid": b["id"], "t": b.get("title", ""), "au": (b.get("responsibility") or "").split("||")[0],
                             "y": b.get("publishyear"), "ndc": b.get("ndc") or "", "koma": koma,
                             "h": re.sub(r"\s*/?\s*\d*p?\s*\(\d+\.jp2\)", "", hl[0])[:80] if hl else "", "kw": kw}
        time.sleep(1)
    L = sorted(hits.values(), key=lambda x: (not str(x["ndc"]).startswith("778"), -(x["y"] or 0) if False else (x["y"] or 9999)))
    L = sorted(L, key=lambda x: not str(x["ndc"]).startswith("778"))[:8]
    for x in L:
        x["u"] = f"https://dl.ndl.go.jp/pid/{x['pid']}/1/{x['koma']}" if x["koma"] else f"https://dl.ndl.go.jp/pid/{x['pid']}"
    out[f["fid"]] = L
    if i % 25 == 0: print(i, f["title"], len(L))
json.dump(out, open("data/ndl.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("本が見つかった作品:", sum(1 for v in out.values() if v), "/", len(films), "うち映画の本(NDC778)あり:", sum(1 for v in out.values() if any(str(x['ndc']).startswith('778') for x in v)))
