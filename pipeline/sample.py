"""ネットワーク不要の合成サンプルデータ(UI確認用)。実在企業の実績値ではない。
実行: python -m pipeline.sample
"""
import math
import random
from datetime import date, timedelta

from . import etf
from .config import load_screening, load_tickers, now_jst, write_dataset
from .metrics import build
from .relative import annotate


NAMES = {"8058": "三菱商事", "8031": "三井物産", "8001": "伊藤忠商事", "9433": "KDDI", "9434": "ソフトバンク",
         "9432": "日本電信電話", "2914": "日本たばこ産業", "8316": "三井住友FG", "8766": "東京海上HD",
         "5020": "ENEOSホールディングス"}
SECTORS = {"8058": "卸売業", "8031": "卸売業", "8001": "卸売業", "9433": "情報・通信業", "9434": "情報・通信業",
           "9432": "情報・通信業", "2914": "食料品", "8316": "銀行業", "8766": "保険業", "5020": "石油・石炭製品"}
SIZES = {"8058": "大型", "8031": "大型", "8001": "大型", "9433": "大型", "9434": "大型", "9432": "大型",
         "2914": "大型", "8316": "大型", "8766": "大型", "5020": "中型"}
STYLES = {"9433": "ディフェンシブ", "9434": "ディフェンシブ", "9432": "ディフェンシブ"}   # 通信大手は個別に上書き


def gen(code, policy, today, name=None, extra=None):
    rnd = random.Random(int(code) if code.isdigit() else code)   # 285A のような英字入りのコードもある
    px, start = rnd.uniform(1200, 4500), today - timedelta(days=11 * 365)
    prices, d, p = [], start, px
    while d <= today:
        if d.weekday() < 5:
            p *= math.exp(rnd.gauss(0.0003, 0.013))
            prices.append((d.isoformat(), round(p, 1)))
        d += timedelta(days=1)
    base = prices[-1][1] * rnd.uniform(0.030, 0.045) / 1.0
    mode = rnd.choice(["grow", "grow", "flat", "cut"])
    divs, yr = [], today.year - 12
    amt = base * 0.55
    while yr <= today.year:
        amt *= {"grow": rnd.uniform(1.03, 1.12), "flat": 1.0, "cut": rnd.choice([0.7, 1.05, 1.05])}[mode]
        for mth in (3, 9):
            ds = date(yr, mth, 28)
            if ds <= today:
                divs.append((ds.isoformat(), round(amt / 2, 2)))
        yr += 1
    f = {"per": round(rnd.uniform(7, 24), 1), "pbr": round(rnd.uniform(0.7, 2.6), 2),
         "roe": round(rnd.uniform(6, 18), 1), "payout": round(rnd.uniform(30, 85), 1),
         "eps": round(prices[-1][1] / 12, 1), "op_margin": round(rnd.uniform(5, 25), 1),
         "revenue_growth": round(rnd.uniform(-5, 12), 1), "earnings_growth": round(rnd.uniform(-15, 20), 1),
         "market_cap": int(rnd.uniform(2, 20) * 1e12),
         "debt_to_equity": round(rnd.uniform(10, 250), 1), "current_ratio": round(rnd.uniform(0.8, 2.5), 2),
         "fcf": rnd.uniform(-0.1, 1.5) * 3e11, "shares": rnd.uniform(5e8, 4e9),
         "fwd_per": round(rnd.uniform(7, 24), 1), "fwd_eps": round(prices[-1][1] / 13, 1),
         "yield5y_avg": round(rnd.uniform(2, 5), 2), "fwd_dps": round(prices[-1][1] * rnd.uniform(0.02, 0.05), 1), "ex_div_date": f"{today.year + 1}-03-30",
         "earnings_date": (today + timedelta(days=rnd.randint(3, 75))).isoformat(), "inst_pct": round(rnd.uniform(15, 60), 1),
         "target_mean": round(prices[-1][1] * rnd.uniform(0.9, 1.3), 1), "target_n": rnd.randint(1, 12), "rec_key": "buy",
         "w52_high": round(max(p[1] for p in prices[-250:]) * 1.02, 1), "w52_low": round(min(p[1] for p in prices[-250:]) * 0.98, 1),
         "beta": round(rnd.uniform(0.3, 1.3), 2)}
    rev = rnd.uniform(3, 15) * 1e12
    fin = []
    eps0, eps_g = rnd.uniform(150, 400), rnd.uniform(-0.06, 0.12)   # EPSは、年ごとに、ある程度なめらかに増減する
    for y in range(today.year - 4, today.year):
        rev *= rnd.uniform(0.95, 1.1)
        fin.append({"year": y, "period_end": f"{y}-03-31", "revenue": rev, "op_income": rev * f["op_margin"] / 100,
                    "net_income": rev * f["op_margin"] / 100 * 0.7, "eps": round(eps0 * (1 + eps_g) ** (y - (today.year - 4)), 1)})
    quarterly = []
    for k in range(6, -1, -1):   # 直近7四半期(最新は前四半期末)
        m_ = (today.month - 1) // 3 * 3 - 3 * k
        y_, mo_ = today.year + (m_ - 1) // 12, (m_ - 1) % 12 + 1
        q = rev / 4 * rnd.uniform(0.9, 1.1)
        quarterly.append({"period_end": f"{y_}-{mo_:02d}-{[31,28,31,30,31,30,31,31,30,31,30,31][mo_-1]}", "revenue": q,
                          "op_income": q * f["op_margin"] / 100 * rnd.uniform(0.6, 1.4), "net_income": q * f["op_margin"] / 100 * 0.7 * rnd.uniform(0.5, 1.5)})
    return {"code": code, "name": name or NAMES.get(code, code), "sector": SECTORS.get(code), "size": SIZES.get(code),
            "style": STYLES.get(code), "policy": policy, "watch": True, **(extra or {}),
            "market": rnd.choices(["プライム", "スタンダード", "グロース"], weights=[8, 2, 1])[0],
            "prices": prices, "dividends": divs, "fundamentals": f,
            "balance": [{"period_end": x["period_end"], "equity": 1e11 * rnd.uniform(0.8, 1.4) * (1 + 0.04 * i),
                         "shares": 1e8, "assets": (assets := 1e11 * rnd.uniform(1.6, 5.0)),
                         "retained": assets * rnd.uniform(0.1, 0.5), "cash": assets * rnd.uniform(0.04, 0.3) * (1 + 0.03 * i),
                         "cur_assets": assets * rnd.uniform(0.3, 0.7), "liabilities": assets * rnd.uniform(0.3, 0.7),
                         "invest": assets * rnd.uniform(0, 0.15),
                         "debt": rnd.choice([0.0, assets * rnd.uniform(0.01, 0.06), assets * rnd.uniform(0.1, 0.4)])} for i, x in enumerate(fin)],
            "cashflow": [{"period_end": x["period_end"], "op_cf": x["net_income"] * rnd.uniform(0.8, 2.2),
                          "div_paid": x["net_income"] * rnd.uniform(0.2, 0.6), "buyback": x["net_income"] * rnd.uniform(0, 0.3),
                          "capex": -x["net_income"] * 0.4,
                          "inv_cf": -x["net_income"] * rnd.uniform(0.3, 1.2), "fin_cf": -x["net_income"] * rnd.uniform(0.2, 0.9),
                          "fcf": x["net_income"] * rnd.uniform(0.2, 1.6)} for x in fin],
            "avg_turnover": rnd.uniform(5e6, 5e9), "financials": fin, "quarterly": quarterly, "full_on": today.isoformat(),
            "profile": {"business": f"{name or NAMES.get(code, code)} is a synthetic sample company used only to check the screen. "
                                    "It operates several business segments, sells products and services in Japan and overseas, and pays a regular dividend.",
                        "industry": "Sample Industry", "website": "https://example.com", "employees": rnd.randint(500, 80000)}}


def main(mock=False):
    """合成データを出力する。mock=True は更新ジョブの動作確認用(画面に「モック」の帯を出す)。"""
    today = date.today()
    tickers = load_tickers()
    quality = load_screening().get("quality")
    stocks = [build(gen(t["code"], t.get("policy", ""), today, t.get("name"), {k: v for k, v in t.items() if k.startswith("policy_")}), today, quality=quality) for t in tickers]
    annotate(stocks)
    write_dataset(stocks, today, sample=True, failed=[], quality=quality, mock=mock, generated_at=now_jst())
    etf.main(mock=mock)
    for s in stocks:
        m = s["metrics"]
        print(s["code"], s["name"], m["yield"], m["increase_years"], m["nocut_years"], s["signal"]["score"], s["signal"]["label"])


if __name__ == "__main__":
    main()
