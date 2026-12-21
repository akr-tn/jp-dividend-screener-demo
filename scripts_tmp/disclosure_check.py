"""配当の発表(増配・減配・予想修正)を、無料で、一次情報から取れるかを調べる(使い捨て)。
A) TDnet(適時開示)の、日ごとの一覧ページ(公式)
B) TDnet を JSON にしている、無料の公開API(Yanoshin。非公式)
C) EDINET API v2(金融庁。キーが要る。キーなしの返事で、届くかだけ確かめる)
D) JPX の、配当の予想修正などの、開示の検索ページ
"""
import json, re, sys, urllib.request, urllib.error
from datetime import date, timedelta

UA = {"User-Agent": "Mozilla/5.0 (research; contact: none)"}


def get(url, n=600, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b = r.read()
            return r.status, r.headers.get("content-type"), len(b), b
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type"), 0, (e.read() or b"")[:n]
    except Exception as e:
        return None, type(e).__name__, 0, str(e).encode()


def show(title, res, preview=400):
    st, ct, n, b = res
    print(f"[{title}] status={st} type={ct} bytes={n}")
    if b:
        try:
            t = b.decode("utf-8", "replace")
        except Exception:
            t = repr(b[:preview])
        print("   ", re.sub(r"\s+", " ", t)[:preview])


d = date.today()
while d.weekday() >= 5:
    d -= timedelta(days=1)
d -= timedelta(days=1)
while d.weekday() >= 5:
    d -= timedelta(days=1)
ymd = d.strftime("%Y%m%d")
print("対象の日:", ymd)

print("== A) TDnet 公式の、日ごとの一覧")
show("A1 一覧(1ページ目)", get(f"https://www.release.tdnet.info/inbs/I_list_001_{ymd}.html"), 500)

print("== B) Yanoshin TDnet WebAPI")
for u in (f"https://webapi.yanoshin.jp/webapi/tdnet/list/{ymd}.json?limit=300",
          "https://webapi.yanoshin.jp/webapi/tdnet/list/recent.json?limit=20"):
    st, ct, n, b = get(u)
    show("B " + u[-40:], (st, ct, n, b[:300] if st != 200 else b[:300]), 300)
    if st == 200:
        try:
            j = json.loads(get(u)[3].decode("utf-8"))
            items = [x["Tdnet"] for x in j.get("items", [])]
            print("    件数", len(items), "/ total", j.get("total_count"))
            kw = re.compile(r"配当|増配|減配|株主還元")
            hit = [x for x in items if kw.search(x.get("title", ""))]
            print("    配当関係", len(hit))
            for x in hit[:10]:
                print("     ", x.get("company_code"), x.get("company_name"), "|", x.get("title"), "|", x.get("pubdate"))
            if items:
                print("    項目", sorted(items[0].keys()))
        except Exception as e:
            print("    JSON の読み取りに失敗", e)

print("== C) EDINET API v2(キーなし)")
show("C1", get(f"https://api.edinet-fsa.go.jp/api/v2/documents.json?date={d.isoformat()}&type=1"), 300)

print("== D) JPX")
show("D1 開示検索", get("https://www.jpx.co.jp/listing/disclosure/index.html"), 200)
