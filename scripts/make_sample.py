"""ネットワーク不要の合成サンプルデータ(UI確認用)。実在企業の実績値ではない。"""
import json, math, random, sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import build

ROOT = Path(__file__).resolve().parent.parent
NAMES = {"8058": "三菱商事", "8031": "三井物産", "8001": "伊藤忠商事", "9433": "KDDI", "9434": "ソフトバンク",
         "9432": "日本電信電話", "2914": "日本たばこ産業", "8316": "三井住友FG", "8766": "東京海上HD",
         "5020": "ENEOSホールディングス"}
SECTORS = {"8058": "商社", "8031": "商社", "8001": "商社", "9433": "通信", "9434": "通信", "9432": "通信",
           "2914": "食品・たばこ", "8316": "銀行", "8766": "保険", "5020": "エネルギー"}


def gen(code, policy, today, name=None):
    rnd = random.Random(int(code))
    px, start = rnd.uniform(1200, 4500), today - timedelta(days=6 * 365)
    prices, d, p = [], start, px
    while d <= today:
        if d.weekday() < 5:
            p *= math.exp(rnd.gauss(0.0003, 0.013))
            prices.append((d.isoformat(), round(p, 1)))
        d += timedelta(days=1)
    base = prices[-1][1] * rnd.uniform(0.030, 0.045) / 1.0
    mode = rnd.choice(["grow", "grow", "flat", "cut"])
    divs, yr = [], today.year - 8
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
         "market_cap": int(rnd.uniform(2, 20) * 1e12)}
    rev = rnd.uniform(3, 15) * 1e12
    fin = []
    for y in range(today.year - 4, today.year):
        rev *= rnd.uniform(0.95, 1.1)
        fin.append({"year": y, "revenue": rev, "op_income": rev * f["op_margin"] / 100,
                    "net_income": rev * f["op_margin"] / 100 * 0.7, "eps": round(rnd.uniform(150, 400), 1)})
    return {"code": code, "name": name or NAMES.get(code, code), "sector": SECTORS.get(code), "policy": policy,
            "prices": prices, "dividends": divs, "fundamentals": f, "financials": fin}


def main():
    today = date.today()
    tickers = json.loads((ROOT / "tickers.json").read_text())
    stocks = [build(gen(t["code"], t.get("policy", ""), today, t.get("name")), today) for t in tickers]
    out = {"generated": today.isoformat(), "sample": True, "failed": [], "stocks": stocks}
    (ROOT / "public/data/stocks.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    for s in stocks:
        m = s["metrics"]
        print(s["code"], s["name"], m["yield"], m["increase_years"], m["nocut_years"], s["signal"]["score"], s["signal"]["label"])


main()
