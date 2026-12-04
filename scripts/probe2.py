import json, urllib.parse, urllib.request
UA = {"User-Agent": "eigashi/0.1 (https://github.com/nzanke/eigashi)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read().decode()
q = 'SELECT ?item ?v WHERE { ?item wdt:P13904 ?v } LIMIT 8'
print(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q))[:1500])
q = 'SELECT (COUNT(*) AS ?n) WHERE { ?item wdt:P13904 ?v }'
print(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q))[-200:])
