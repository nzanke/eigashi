"""Filmarks の配信ページから U-NEXT の配信状況（見放題・レンタル）と作品ページの URL を取る。
--test N：N本だけ調べて結果を表示（保存しない）。"""
import csv, json, os, re, sys, time, html, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (eigashi; https://github.com/nzanke/eigashi)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
        return r.read().decode("utf-8", "replace")

def unext(fid):
    b = get(f"https://filmarks.com/movies/{fid}/vod")
    rows = re.findall(r'<tr class="c-table__row">((?:(?!</tr>).)*?alt="U-NEXT"(?:(?!</tr>).)*?)</tr>', b, re.S)
    if not rows: return None
    res = {"types": [], "url": None}
    for r in rows:
        for t in ("見放題", "レンタル", "購入"):
            if re.search(r'<td class="c-table__item">' + t, r) and t not in res["types"]: res["types"].append(t)
        m = re.search(r"(SID\d{5,})", r)
        if m and not res["url"]: res["url"] = f"https://video.unext.jp/title/{m.group(1)}"
    return res

films = list(csv.DictReader(open("data/films_src.csv", encoding="utf-8")))
TEST = int(sys.argv[sys.argv.index("--test") + 1]) if "--test" in sys.argv else 0
out = json.load(open("data/unext.json", encoding="utf-8")) if os.path.exists("data/unext.json") else {}
todo = ["34285", "14661", "7743", "35598", "1081", "2381", "6075"] if TEST else [f["fid"] for f in films if f["fid"] not in out]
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
    pass
else:
    json.dump(out, open("data/unext.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("U-NEXTあり", sum(1 for v in out.values() if v), "/", len(out))
    import runpy; runpy.run_path("scripts/build.py", run_name="__main__")
