"""配当の「直近12か月」が、Yahooの値と大きくずれる銘柄を、生データで確かめる(使い捨て。マージしない)。
各銘柄で、yfinance の配当(日付・額)・株式分割(日付・比率)・info の配当まわりの値・株価の前後を出す。"""
import datetime as dt
import yfinance as yf

CODES = ["7921", "8803", "7500", "1384", "1799", "9782", "8388", "7740", "9322", "4471"]
today = dt.date.today()
print("today", today)
for c in CODES:
    t = yf.Ticker(c + ".T")
    print("=" * 70, c)
    try:
        d = t.dividends
        d = d[d.index >= str(today - dt.timedelta(days=900))]
        print("配当(直近約2.5年)  日付 額:")
        for i, v in d.items():
            print("  ", i.strftime("%Y-%m-%d"), round(float(v), 4))
        s = t.splits
        s = s[s.index >= "2022-01-01"]
        print("分割:", [(i.strftime("%Y-%m-%d"), float(v)) for i, v in s.items()])
        info = t.info or {}
        print("info:", {k: info.get(k) for k in ("dividendRate", "dividendYield", "trailingAnnualDividendRate", "trailingAnnualDividendYield", "lastDividendValue", "lastDividendDate", "fiveYearAvgDividendYield", "payoutRatio", "currentPrice", "regularMarketPrice")})
        h = t.history(period="1y", auto_adjust=False)
        print("株価(調整なし) 直近:", [(i.strftime("%m-%d"), round(float(v), 1)) for i, v in h["Close"].tail(3).items()], "約6か月前:", round(float(h["Close"].iloc[len(h)//2]), 1))
    except Exception as e:  # noqa: BLE001
        print("ERR", type(e).__name__, str(e)[:120])
