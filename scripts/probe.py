"""取得先がGitHub Actionsから使えるかを確かめる下調べ。"""
import json, re, urllib.parse, urllib.request

UA = {"User-Agent": "eigashi-probe/0.1 (https://github.com/nzanke)"}

def get(url, n=600):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            print(f"== {r.status} {url}\n{body[:n]}\n")
            return body
    except Exception as e:
        print(f"== ERR {url}\n{e}\n")
        return ""

# 1. Filmarks の作品ページ（原題が取れるか）
b = get("https://filmarks.com/movies/59966", 200)
for pat in [r"原題[^<]{0,5}<[^>]*>([^<]+)", r"原題・英題[^<]*</[^>]+>\s*<[^>]+>([^<]+)", r'"alternateName":"([^"]+)"']:
    m = re.search(pat, b)
    print("pattern", pat, "->", m.group(1) if m else None)
i = b.find("原題")
print("around 原題:", b[i-200:i+400] if i >= 0 else "none")

# 2. Wikidata: Filmarks ID のプロパティ
q = 'SELECT ?p ?l WHERE { ?p a wikibase:Property; rdfs:label ?l. FILTER(LANG(?l)="en" && CONTAINS(LCASE(?l),"filmarks")) }'
get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q), 1500)

# 3. Wikidata: 1945年までの映画で動画のあるもの
q = '''SELECT (COUNT(DISTINCT ?f) AS ?n) WHERE { ?f wdt:P31/wdt:P279* wd:Q11424; wdt:P577 ?d.
 FILTER(YEAR(?d) <= 1946) { ?f wdt:P10 [] } UNION { ?f wdt:P724 [] } UNION { ?f wdt:P1651 [] } }'''
get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q), 600)

# 4. 国会図書館
kw = urllib.parse.quote("月世界旅行")
get(f"https://lab.ndl.go.jp/dl/api/page/search?keyword={kw}&size=3", 1500)
get(f"https://lab.ndl.go.jp/dl/api/book/search?keyword={kw}&size=3", 800)
get(f"https://ndlsearch.ndl.go.jp/api/opensearch?any={kw}&cnt=2", 800)
get(f"https://dl.ndl.go.jp/api/search?keyword={kw}", 800)
get(f"https://dl.ndl.go.jp/search/searchResult?keyword={kw}&searchCodeType=FT", 800)
