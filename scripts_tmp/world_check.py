"""ワールド(3612)が、なぜ、候補に入らなかったかを調べる(使い捨て)。選別と同じ関数で、実データに条件を当てる。"""
import json
from datetime import date
import yfinance as yf
from pipeline import screen
from pipeline.metrics import best_streaks

cfg = json.load(open("screening.json"))
q = cfg["quality"]
print("条件: 利回り", cfg["min_yield"], "〜", cfg["max_yield"], "/ 非減配", cfg["min_nocut_years"], "年以上 / 優良 非減配", q["min_nocut_years"], "年・利回り", q["min_yield"], "以上")

uni = screen.load_universe(cfg["markets"])
print("universe に 3612 がある:", [u for u in uni if u[0] == "3612"])

st = screen.screen_stats(["3612"], batch=1, pause=0)
print("screen_stats:", st)

t = yf.Ticker("3612.T")
d = t.history(period="11y", auto_adjust=False)
div = d["Dividends"]; div = div[div > 0]
print("配当の履歴(Yahoo):")
for ts, v in div.items():
    print("  ", ts.strftime("%Y-%m-%d"), v)
print("最終株価:", float(d["Close"].dropna().iloc[-1]), "/ 分割:", t.splits.tail(5).to_dict() if hasattr(t, "splits") else None)
divs = [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in div.items()]
print("best_streaks(12通りの最大):", best_streaks(divs, date.today()))
s = st.get("3612")
if s:
    print("利回り条件", cfg["min_yield"] <= s["yield"] <= cfg["max_yield"], "/ 非減配条件", s["nocut_years"] >= cfg["min_nocut_years"])
else:
    print("screen_stats に出ない(配当なし・株価なし・取得失敗のいずれか)")
