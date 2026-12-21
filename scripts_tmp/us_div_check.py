"""KO・PG・PEP・MO・WMT の配当の履歴(年ごとの回数と合計)を見て、連続増配が短く出る原因を調べる(使い捨て)。"""
import yfinance as yf
from collections import defaultdict
for sym in ("KO", "PG", "PEP", "MO", "WMT", "JNJ"):
    d = yf.Ticker(sym).dividends
    by = defaultdict(lambda: [0, 0.0])
    for i, v in d.items():
        by[i.year][0] += 1
        by[i.year][1] += float(v)
    ys = sorted(by)
    print(sym, "最初", ys[0], "最後", ys[-1], "件数", len(d))
    print("  年:回数/合計 ->", " ".join(f"{y}:{by[y][0]}/{by[y][1]:.3f}" for y in ys[-30:]))
    # 回数が通常と違う年
    from statistics import mode
    m = mode(by[y][0] for y in ys[-30:])
    print("  通常", m, "回。違う年:", [(y, by[y][0]) for y in ys[-30:] if by[y][0] != m])
