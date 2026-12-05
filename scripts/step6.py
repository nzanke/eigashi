"""Filmarks の配信ページから U-NEXT の配信状況（見放題・レンタル）と作品ページの URL を取る。
--test N：N本だけ調べて結果を表示（保存しない）。"""
import csv, json, os, re, sys, time, html, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (eigashi; https://github.com/nzanke/eigashi)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
        return r.read().decode("utf-8", "replace")

def unext(fid):
    b = get(f"https://filmarks.com/movies/{fid}/vod")
    i = b.find("U-NEXT")
    if i < 0: return None
    # U-NEXT の区画を切り出す（次の配信サービス名まで）
    seg = b[i:i + 6000]
    types = [t for t in ("見放題", "レンタル", "購入") if t in seg[:3000]]
    sid = re.search(r"(SID\d{5,})", html.unescape(urllib.parse.unquote(seg)))
    url = f"https://video.unext.jp/title/{sid.group(1)}" if sid else None
    if not url:
        m = re.search(r'href="([^"]*unext[^"]*)"', seg)
        url = html.unescape(m.group(1)) if m else None
    return {"types": types, "url": url}

films = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))
TEST = int(sys.argv[sys.argv.index("--test") + 1]) if "--test" in sys.argv else 0
out = json.load(open("data/unext.json", encoding="utf-8")) if os.path.exists("data/unext.json") else {}
todo = ["34285", "14661", "7743", "35598", "1081"] if TEST else [f["fid"] for f in films if f["fid"] not in out]
for k, fid in enumerate(todo[:TEST] if TEST else todo):
    try:
        r = unext(fid)
        out[fid] = r or {}
        if TEST: print(fid, r)
    except Exception as e:
        print("失敗", fid, str(e)[:120])
    time.sleep(0.8)
    if not TEST and k % 100 == 0: print(k, "/", len(todo))
if TEST:
    for fid in ("34285", "1081"):
        b = get(f"https://filmarks.com/movies/{fid}/vod")
        b = b[b.find("</header>"):]
        print(fid, "vodを含むclass:", sorted(set(re.findall(r'class="([^"]*vod[^"]*)"', b)))[:15])
        for m in list(re.finditer("U-NEXT", b))[:3]:
            print("  周辺:", re.sub(r"\s+", " ", b[max(0, m.start() - 250):m.start() + 450]))
else:
    json.dump(out, open("data/unext.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("U-NEXTあり", sum(1 for v in out.values() if v), "/", len(out))
    import runpy; runpy.run_path("scripts/build.py", run_name="__main__")
