"""動画リンクの中身（解像度・長さ・出どころ）を調べて data/quality.json に保存する。
Commons と Internet Archive は公式APIで、YouTube は yt-dlp で調べる。
最後に、リンクのない作品の一部で YouTube 検索を試す（--search を付けたとき）。"""
import json, re, subprocess, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}
D = "data"

def get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

films = json.load(open(f"{D}/films.json", encoding="utf-8"))
try:
    Q = json.load(open(f"{D}/quality.json", encoding="utf-8"))
except Exception:
    Q = {}

def commons(u):
    name = urllib.parse.unquote(u.split("/File:", 1)[1]).replace("_", " ")
    j = get("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=size|mediatype|metadata&titles=" + urllib.parse.quote("File:" + name))
    p = next(iter(j["query"]["pages"].values()))
    ii = (p.get("imageinfo") or [{}])[0]
    dur = None
    for m in ii.get("metadata") or []:
        if m.get("name") in ("playtime_seconds", "length"):
            try: dur = float(m["value"])
            except Exception: pass
    return {"h": ii.get("height"), "w": ii.get("width"), "dur": dur, "size": ii.get("size"), "by": "Wikimedia Commons"}

def ia(u):
    ident = u.rstrip("/").split("/details/", 1)[1].split("/")[0]
    j = get(f"https://archive.org/metadata/{ident}")
    best_h, dur = 0, None
    for f in j.get("files", []):
        if not re.search(r"\.(mp4|mpeg|mpg|m4v|mkv|webm|ogv|avi|mov)$", f.get("name", ""), re.I):
            continue
        try: h = int(f.get("height") or 0)
        except Exception: h = 0
        best_h = max(best_h, h)
        try: dur = max(dur or 0, float(f.get("length") or 0)) or dur
        except Exception:
            m = re.match(r"(\d+):(\d+)(?::(\d+))?", str(f.get("length", "")))
            if m:
                a = [int(x or 0) for x in m.groups()]
                sec = a[0] * 3600 + a[1] * 60 + a[2] if m.group(3) else a[0] * 60 + a[1]
                dur = max(dur or 0, sec)
    md = j.get("metadata", {})
    col = md.get("collection")
    col = col if isinstance(col, list) else [col] if col else []
    return {"h": best_h or None, "dur": dur, "by": "Internet Archive", "col": [c for c in col if c][:3], "uploader": md.get("uploader", "")[:40] if isinstance(md.get("uploader"), str) else ""}

def ytdlp(arg, extra=()):
    r = subprocess.run(["yt-dlp", "-J", "--skip-download", "--no-warnings", *extra, arg], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[-200:])
    return json.loads(r.stdout)

def yt(u):
    j = ytdlp(u)
    hs = [f.get("height") or 0 for f in j.get("formats", []) if f.get("vcodec") not in (None, "none")]
    return {"h": max(hs) if hs else j.get("height"), "dur": j.get("duration"), "by": j.get("channel") or j.get("uploader") or "YouTube",
            "views": j.get("view_count"), "title": (j.get("title") or "")[:80]}

TEST = int(sys.argv[sys.argv.index("--test") + 1]) if "--test" in sys.argv else 0
from concurrent.futures import ThreadPoolExecutor
urls = []
seen = {"c": 0, "i": 0, "y": 0}
for f in films:
    for v in f.get("v", []):
        u = v["u"]
        if u in Q and Q[u].get("ok"): continue
        k = "c" if "wikimedia" in u else "i" if "archive.org" in u else "y" if "youtu" in u else None
        if not k: continue
        if k == "y" and "--no-yt" in sys.argv: continue
        if TEST and seen[k] >= TEST: continue
        seen[k] += 1; urls.append(u)
print("調べるリンク", len(urls), seen)
n_ok = n_ng = 0
yt_blocked = False
def check(u):
    global n_ok, n_ng, yt_blocked
    if True:
        try:
            if "commons.wikimedia.org" in u: info = commons(u)
            elif "archive.org" in u: info = ia(u)
            else:
                if yt_blocked: return
                info = yt(u)
            info["ok"] = True; Q[u] = info; n_ok += 1
            if TEST: print("OK", u[:70], {k: info.get(k) for k in ("h", "dur", "by")})
        except Exception as e:
            msg = str(e)
            Q[u] = {"ok": False, "err": msg[:160]}; n_ng += 1
            print("NG", u[:70], msg[:160])
            if "youtu" in u and ("Sign in" in msg or "bot" in msg):
                yt_blocked = True; print("YouTube に止められた")
with ThreadPoolExecutor(6) as ex:
    list(ex.map(check, urls))
print(f"既存リンクの調査: 成功 {n_ok}、失敗 {n_ng}、YouTube 停止 {yt_blocked}")

# リンクのない作品で YouTube 検索を試す
if "--search" in sys.argv and not yt_blocked:
    orig = json.load(open(f"{D}/filmarks_orig.json", encoding="utf-8"))
    cand = json.load(open(f"{D}/yt_candidates.json", encoding="utf-8")) if __import__("os").path.exists(f"{D}/yt_candidates.json") else {}
    limit = int(sys.argv[sys.argv.index("--search") + 1]) if len(sys.argv) > sys.argv.index("--search") + 1 else 10
    todo = [f for f in sorted(films, key=lambda x: -x["mark"]) if f["fid"] not in cand][:limit]
    for f in todo:
        q = f"{orig.get(f['fid']) or f['title']} {f['year']}"
        try:
            j = ytdlp(f"ytsearch8:{q}", ("--flat-playlist",))
            res = []
            for e in j.get("entries", []):
                d = e.get("duration") or 0
                want = (f.get("min") or 0) * 60
                if want and not (0.6 * want <= d <= 1.6 * want + 60): continue
                res.append({"id": e.get("id"), "title": (e.get("title") or "")[:80], "ch": e.get("channel") or e.get("uploader"), "dur": d, "views": e.get("view_count")})
            for r in res[:3]:   # 上位3件だけ解像度を調べる
                try:
                    k = yt("https://www.youtube.com/watch?v=" + r["id"]); r["h"] = k["h"]
                except Exception as e:
                    r["h"] = None
                time.sleep(1)
            cand[f["fid"]] = {"q": q, "res": res[:5]}
            print("検索", f["title"], "→", [(r["ch"], r.get("h"), r["dur"]) for r in res[:3]])
        except Exception as e:
            print("検索失敗", f["title"], str(e)[:200])
            if "Sign in" in str(e) or "bot" in str(e): break
        time.sleep(1.5)
    json.dump(cand, open(f"{D}/yt_candidates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

json.dump(Q, open(f"{D}/quality.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

import runpy
runpy.run_path("scripts/build.py", run_name="__main__")
