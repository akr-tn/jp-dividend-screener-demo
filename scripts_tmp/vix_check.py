"""使い捨て: Yahoo Finance から、恐怖指数(VIX など)が取れるかを確かめる。確認が終わったら、このブランチごと消す。"""
import sys
import time

import yfinance as yf

CANDIDATES = [
    ("^VIX", "VIX(S&P500のボラティリティ指数)"), ("^VXN", "VXN(ナスダック100)"), ("^VIX9D", "VIX 9日"), ("^VIX3M", "VIX 3か月"),
    ("^VVIX", "VVIX(VIXのVIX)"), ("^SKEW", "SKEW"), ("^MOVE", "MOVE(米国債)"), ("^OVX", "OVX(原油)"), ("^GVZ", "GVZ(金)"),
    ("^JNIV", "日経VI(候補1)"), ("^NKVI", "日経VI(候補2)"), ("^N225VI", "日経VI(候補3)"), ("^VXJ", "日経VI(候補4)"),
    ("1552.T", "国際のETF VIX短期先物指数(東証)"), ("VIXY", "VIX短期先物ETF(米)"),
]
for sym, label in CANDIDATES:
    for n in range(2):
        try:
            h = yf.Ticker(sym).history(period="11y", auto_adjust=False)
            c = h["Close"].dropna()
            if len(c) == 0:
                print(f"NG   {sym:8s} {label}: データなし")
            else:
                cur = float(c.iloc[-1])
                pct = round(float((c <= cur).mean()) * 100)
                print(f"OK   {sym:8s} {label}: {len(c)}日 {c.index[0].date()}〜{c.index[-1].date()} 最新{cur:.2f} 最小{c.min():.2f} 最大{c.max():.2f} 中央{c.median():.2f} 位置(下から){pct}%")
            break
        except Exception as e:
            print(f"ERR  {sym:8s} {label}: {type(e).__name__} {str(e)[:80]}")
            time.sleep(3)
    time.sleep(1)
# VIXの、あとで使う形(週ごと)にして、件数を見る
c = yf.Ticker("^VIX").history(period="11y")["Close"].dropna()
print("VIX weekly points", len(c.iloc[::5]))
sys.stdout.flush()
