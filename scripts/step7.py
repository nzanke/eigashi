"""Internet Archive のアイテムが今も公開されているか確かめる（消えたものは quality.json に dead を付ける）。
--test N：N件だけ調べて結果を表示（保存しない）。"""
import json, sys, time, urllib.request

UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
        return r.status, r.read().decode("utf-8", "replace")

films = json.load(open("data/films.json", encoding="utf-8"))
Q = json.load(open("data/quality.json", encoding="utf-8"))
urls = sorted({x["u"] for f in films for x in f.get("v", []) if "archive.org/details/" in x["u"]})
TEST = int(sys.argv[sys.argv.index("--test") + 1]) if "--test" in sys.argv else 0
if TEST: urls = urls[:TEST]
dead = 0
for u in urls:
    ident = u.split("/details/", 1)[1].split("/")[0]
    try:
        st, body = get(f"https://archive.org/metadata/{ident}")
        j = json.loads(body) if body.strip().startswith("{") else {}
        reason = None
        if not j: reason = "メタデータなし"
        elif j.get("is_dark"): reason = "非公開（is_dark）"
        elif not j.get("metadata"): reason = "メタデータが空"
        elif not any(f.get("name", "").lower().endswith((".mp4", ".mpeg", ".mpg", ".ogv", ".webm", ".mkv", ".avi", ".mov", ".m4v")) for f in j.get("files", [])): reason = "動画ファイルなし"
        # 念のため、アイテムのページ自体の表示も確かめる
        if not reason:
            st2, page = get(u)
            if "This item is no longer available" in page or "Item cannot be found" in page: reason = "ページに「no longer available」"
    except Exception as e:
        reason = "取得失敗: " + str(e)[:60]
    if reason:
        dead += 1
        q = Q.setdefault(u, {}); q["dead"] = reason
    elif u in Q: Q[u].pop("dead", None)
    if TEST: print("消えている" if reason else "公開中", ident, reason or "")
    time.sleep(0.6)
print(f"IA {len(urls)} 件中、消えている {dead} 件")
if not TEST:
    json.dump(Q, open("data/quality.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    import runpy; runpy.run_path("scripts/build.py", run_name="__main__")
