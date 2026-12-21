"""Yanoshin の開示一覧で、limit を大きくすると、300件を超えて返るか(取りこぼしがないか)を調べる(使い捨て)。"""
import json, urllib.request, unicodedata

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "jp-dividend-screener (personal study)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))

for day in ("20261218", "20261217", "20261216"):
    for lim in (300, 1000, 3000, 10000):
        try:
            d = get(f"https://webapi.yanoshin.jp/webapi/tdnet/list/{day}.json?limit={lim}")
            items = d.get("items") or []
            div = [x for x in items if any(w in unicodedata.normalize("NFKC", x["Tdnet"]["title"]) for w in ("配当", "増配", "減配", "復配", "無配"))]
            print(f"{day} limit={lim}: items={len(items)} total_count={d.get('total_count')} 配当関係={len(div)}")
        except Exception as e:
            print(f"{day} limit={lim}: ERROR {type(e).__name__}: {e}")
d = get("https://webapi.yanoshin.jp/webapi/tdnet/list/20261218.json?limit=3000")
print("keys:", [k for k in d if k != "items"])
times = sorted(x["Tdnet"]["pubdate"] for x in d["items"])
print("最初", times[0], "最後", times[-1], "件数", len(times))
