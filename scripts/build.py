"""films_src.csv・wikidata.json・ndl.json をまとめて、サイトが読む data/films.json を作る（手直しは edits.json 側にあるので消えない）。"""
import csv, html, json, os, re

D = os.path.join(os.path.dirname(__file__), "..", "data")
src = list(csv.DictReader(open(f"{D}/films_src.csv", encoding="utf-8")))
wd = json.load(open(f"{D}/wikidata.json", encoding="utf-8")) if os.path.exists(f"{D}/wikidata.json") else {}
fo = {k: html.unescape(v) for k, v in json.load(open(f"{D}/filmarks_orig.json", encoding="utf-8")).items()} if os.path.exists(f"{D}/filmarks_orig.json") else {}
Q = json.load(open(f"{D}/quality.json", encoding="utf-8")) if os.path.exists(f"{D}/quality.json") else {}
RF = json.load(open(f"{D}/runtime_fix.json", encoding="utf-8")) if os.path.exists(f"{D}/runtime_fix.json") else {}
WM = json.load(open(f"{D}/wd_minutes.json")) if os.path.exists(f"{D}/wd_minutes.json") else {}
AR = (json.load(open(f"{D}/archives.json", encoding="utf-8")) if os.path.exists(f"{D}/archives.json") else {}).get("films", {})
NC = (json.load(open(f"{D}/nico.json", encoding="utf-8")) if os.path.exists(f"{D}/nico.json") else {}).get("films", {})
YB = json.load(open(f"{D}/yt_best.json")) if os.path.exists(f"{D}/yt_best.json") else {}
YC = json.load(open(f"{D}/yt_candidates.json", encoding="utf-8")) if os.path.exists(f"{D}/yt_candidates.json") else {}
UN = json.load(open(f"{D}/unext.json", encoding="utf-8")) if os.path.exists(f"{D}/unext.json") else {}
TC = json.load(open(f"{D}/tab_checks.json", encoding="utf-8")) if os.path.exists(f"{D}/tab_checks.json") else {}
YT_OK, YT_DEAD, IA_DEAD = TC.get("yt_ok", {}), set(TC.get("yt_dead", [])), set(TC.get("ia_dead", []))
def ytid(u):
    m = re.search(r"v=([\w-]{11})", u); return m.group(1) if m else None
CN = ["チェコスロバキア","オーストラリア","オーストリア","アメリカ","フランス","イギリス","ドイツ","ソ連","ロシア","イタリア","デンマーク","ポルトガル","ウクライナ","スウェーデン","オランダ","スペイン","中国","カナダ","日本","ベルギー","ハンガリー","ポーランド","メキシコ","インド","ノルウェー","フィンランド","スイス","ブラジル","アルゼンチン","香港","台湾","韓国","ギリシャ","トルコ","エジプト"]
def splitc(c):
    out, c = [], (c or "").replace("/", "").replace("、", "").strip()
    while c:
        for n in CN:
            if c.startswith(n): out.append(n); c = c[len(n):]; break
        else: out.append(c); break
    if "ソ連" in out and "ロシア" in out: out.remove("ロシア")
    return out
crit = json.load(open(f"{D}/ndl_critics.json", encoding="utf-8")) if os.path.exists(f"{D}/ndl_critics.json") else {"films": {}, "books": {}}
ACC = {"internet": "全員", "ooc": "送信"}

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
    rt = None
    m0 = re.search(r"\d+", f["runtime"] or "")
    fmin = int(RF[f["fid"]]["min"]) if f["fid"] in RF else (int(m0.group()) if m0 else None)
    if fmin: rt = fmin * 60
    alt = None
    wdm = WM.get(w.get("qid", ""), [])
    if fmin and wdm and max(fmin, wdm[0]) >= 5 and f["fid"] not in RF and not any(0.67 <= fmin / x <= 1.5 for x in wdm): alt = round(wdm[0])
    if alt and alt * 60 < rt: rt = alt * 60
    def grade(x, q):
        h, dur = q.get("h"), q.get("dur")
        x["res"] = h; x["dur"] = round(dur) if dur else None; x["by"] = q.get("by", "")
        full = (dur is None or rt is None) or dur >= 0.6 * rt
        x["hq"] = bool(h and h >= 720 and full and dur)
        x["low"] = bool((h and h < 480) or (dur and rt and dur < 0.6 * rt))
        x["part"] = bool(dur and rt and dur < 0.6 * rt)
        x["score"] = (h or 0) + (0 if full else -2000)
    v = [x for x in v if not (ytid(x["u"]) in YT_DEAD or any(("/details/" + d) in x["u"] for d in IA_DEAD))]
    for x in v:
        q = Q.get(x["u"], {})
        yi = ytid(x["u"])
        if yi in YT_OK: q = {"ok": True, "h": YT_OK[yi]["h"], "dur": YT_OK[yi]["dur"], "by": (q.get("by") if q.get("ok") else "") or ""}
        if q.get("ok"): grade(x, q)
        else: x["score"] = -1; x["dead"] = bool(q and not q.get("ok"))
    for a in AR.get(f["fid"], []):
        x = next((x for x in v if x["u"] == a["u"]), None)
        if not x: x = {"u": a["u"], "label": a["by"]}; v.append(x)
        x["off"] = a["by"]
        if a.get("h"): grade(x, {"h": a["h"], "dur": a["dur"], "by": a["by"]})
        else: x.update({"res": None, "dur": None, "by": a["by"], "hq": False, "score": 900})
    for a in NC.get(f["fid"], []):
        if not any(x["u"] == a["u"] for x in v): v.append({"u": a["u"], "label": "ニコニコ", "by": a["by"], "res": None, "dur": None, "hq": False, "score": 100})
    b = YB.get(f["fid"])
    if b and b[0] not in YT_DEAD:
        x = next((x for x in v if ytid(x["u"]) == b[0]), None)
        if not x: x = {"u": "https://www.youtube.com/watch?v=" + b[0], "label": "YouTube"}; v.append(x)
        x.pop("dead", None); grade(x, {"h": b[1], "dur": b[2], "by": x.get("by", "")})
    for c in (YC.get(f["fid"]) or {}).get("res", [])[:3]:
        u = "https://www.youtube.com/watch?v=" + c["id"]
        if any(x["u"] == u for x in v) or c["id"] in YT_DEAD: continue
        if c["id"] in YT_OK: c = {**c, "h": YT_OK[c["id"]]["h"], "dur": YT_OK[c["id"]]["dur"]}
        x = {"u": u, "label": "YouTube", "cand": True}
        grade(x, {"h": c.get("h"), "dur": c.get("dur"), "by": c.get("ch") or ""})
        v.append(x)
    v.sort(key=lambda x: -x.get("score", -1))
    n = []
    for x in crit["films"].get(f["fid"], []):
        b = crit["books"].get(x["pid"], {})
        u = f"https://dl.ndl.go.jp/pid/{x['pid']}/{x.get('vol') or 1}/{x['koma']}" if x.get("koma") else f"https://dl.ndl.go.jp/pid/{x['pid']}"
        n.append({"u": u, "t": b.get("t", ""), "au": b.get("a", ""), "y": (b.get("y") or "")[:4], "koma": x.get("koma"), "h": x.get("h", ""), "acc": ACC.get(b.get("acc"), "")})
    orig = fo.get(f["fid"]) or w.get("orig") or ""
    en = w.get("en") or ""
    out.append({"fid": f["fid"], "year": int(f["year"]), "title": f["title"], "orig": orig or (en if en != f["title"] else ""),
                "en": en, "dir": f["director"], "country": "・".join(splitc(f["country"])), "cs": splitc(f["country"]), "min": fmin, "alt": alt or None,
                "genre": f["genre"], "mark": int(float(f["mark"])), "score": f["score"], "qid": w.get("qid", ""), "v": v, "n": n, "un": UN.get(f["fid"]) or None})
json.dump(out, open(f"{D}/films.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("作品", len(out), "動画あり", sum(1 for x in out if x["v"]), "本あり", sum(1 for x in out if x["n"]))
