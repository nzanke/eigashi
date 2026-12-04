"""films_src.csv・wikidata.json・ndl.json をまとめて、サイトが読む data/films.json を作る（手直しは edits.json 側にあるので消えない）。"""
import csv, json, os, re

D = os.path.join(os.path.dirname(__file__), "..", "data")
src = list(csv.DictReader(open(f"{D}/films_src.csv", encoding="utf-8")))
wd = json.load(open(f"{D}/wikidata.json", encoding="utf-8")) if os.path.exists(f"{D}/wikidata.json") else {}
fo = json.load(open(f"{D}/filmarks_orig.json", encoding="utf-8")) if os.path.exists(f"{D}/filmarks_orig.json") else {}
ndl = json.load(open(f"{D}/ndl.json", encoding="utf-8")) if os.path.exists(f"{D}/ndl.json") else {}

out = []
for f in src:
    w = wd.get(f["fid"], {})
    v = []
    for c in w.get("commons", []):
        v.append({"u": "https://commons.wikimedia.org/wiki/File:" + c.replace(" ", "_"), "label": "Commons"})
    for a in w.get("ia", []):
        v.append({"u": "https://archive.org/details/" + a, "label": "Internet Archive"})
    for y in w.get("yt", []):
        v.append({"u": "https://www.youtube.com/watch?v=" + y, "label": "YouTube"})
    n = [{"u": x["u"], "t": x["t"], "au": x.get("au", ""), "y": x.get("y"), "koma": x.get("koma"), "h": x.get("h", "")} for x in ndl.get(f["fid"], [])]
    m = re.search(r"\d+", f["runtime"] or "")
    orig = fo.get(f["fid"]) or w.get("orig") or ""
    en = w.get("en") or ""
    out.append({"fid": f["fid"], "year": int(f["year"]), "title": f["title"], "orig": orig or (en if en != f["title"] else ""),
                "en": en, "dir": f["director"], "country": f["country"], "min": int(m.group()) if m else None,
                "genre": f["genre"], "mark": int(float(f["mark"])), "score": f["score"], "qid": w.get("qid", ""), "v": v, "n": n})
json.dump(out, open(f"{D}/films.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("作品", len(out), "動画あり", sum(1 for x in out if x["v"]), "本あり", sum(1 for x in out if x["n"]))
