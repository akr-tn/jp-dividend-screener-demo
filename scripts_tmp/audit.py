"""配当利回りが怪しい銘柄を、生データ(yfinance)で分類する(使い捨て。マージしない)。
分類: 分割と同日 / 12か月に配当が多い(権利落ち日のずれ) / 特別配当らしい / Yahooの要約値だけ違う / 問題なし"""
import datetime as dt, json, statistics, sys, time
from concurrent.futures import ThreadPoolExecutor
import yfinance as yf

today = dt.date.today()
codes = json.load(open("scripts_tmp/audit_codes.json"))

def one(c):
    for k in range(3):
        try:
            t = yf.Ticker(c + ".T")
            h = t.history(period="5y", auto_adjust=False)
            divs = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in h["Dividends"].items() if v > 0]
            spl = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in h["Stock Splits"].items() if v > 0]
            info = t.info or {}
            px = float(h["Close"].dropna().iloc[-1]) if len(h) else None
            return c, divs, spl, info, px
        except Exception as e:  # noqa: BLE001
            err = str(e)[:80]; time.sleep(2)
    return c, None, None, {"err": err}, None

def classify(c, divs, spl, info, px):
    d0 = today - dt.timedelta(days=365)
    win = [(d, a) for d, a in divs if dt.date.fromisoformat(d) > d0]
    s = sum(a for _, a in win)
    tags = []
    sd = {d for d, _ in spl}
    for d, a in divs:
        if d in sd and dt.date.fromisoformat(d) > today - dt.timedelta(days=800):
            tags.append("分割と同日")
    # 年あたりの配当回数(直近の3つの完全な暦年)
    cnt = {}
    for d, a in divs:
        y = int(d[:4])
        if today.year - 3 <= y <= today.year - 1: cnt[y] = cnt.get(y, 0) + 1
    typ = statistics.median(cnt.values()) if cnt else None
    if typ and len(win) > typ: tags.append(f"12か月に配当が多い({len(win)}回/通常{typ:g}回)")
    older = [a for d, a in divs if dt.date.fromisoformat(d) <= d0 and dt.date.fromisoformat(d) > today - dt.timedelta(days=365 * 4)]
    if win and older:
        med = statistics.median(older)
        big = [a for _, a in win if a >= 1.8 * med and med > 0]
        if big and len(win) >= 1 and s > 1.4 * (typ or 1) * med: tags.append(f"特別配当らしい(最大{max(big):g}円 / 過去の中央値{med:g}円)")
    rate, tad = info.get("dividendRate"), info.get("trailingAnnualDividendRate")
    if tad is not None and s and abs(tad / s - 1) > 0.25 and not tags: tags.append("Yahooの要約値だけが違う")
    return s, len(win), typ, rate, tad, tags

res = []
with ThreadPoolExecutor(4) as ex:
    for c, divs, spl, info, px in ex.map(one, codes):
        if divs is None: res.append((c, "ERR " + str(info.get("err")), None)); continue
        s, n, typ, rate, tad, tags = classify(c, divs, spl, info, px)
        res.append((c, tags or ["問題なし"], dict(ttm=round(s, 2), n=n, typ=typ, rate=rate, tad=tad, px=px, y=round(s / px * 100, 2) if px else None,
                                              last=[(d, a) for d, a in divs[-5:]], spl=[x for x in spl if x[0] > "2024-01-01"])))
import collections
cnt = collections.Counter(t.split("(")[0] for _, tg, _ in res for t in (tg if isinstance(tg, list) else [tg]))
print("== 集計(複数に当てはまる銘柄は、重複して数える)"); [print(" ", k, v) for k, v in cnt.most_common()]
print("== 銘柄ごと(問題なし以外)")
for c, tg, d in sorted(res, key=lambda r: r[0]):
    if tg == ["問題なし"] or d is None: 
        if d is None: print(c, tg)
        continue
    print(c, "|", " / ".join(tg), "| 12か月合計", d["ttm"], f"({d['n']}回)", "利回り", d["y"], "| Yahoo予想", d["rate"], "Yahoo12か月", d["tad"], "| 直近", d["last"], "分割", d["spl"])
print("== 問題なし:", sorted(c for c, tg, d in res if tg == ["問題なし"]))
