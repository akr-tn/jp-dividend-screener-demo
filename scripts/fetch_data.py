"""yfinance(無料)で取得し web/data/stocks.json を生成する。GitHub Actions で毎日実行。"""
import json, sys, time
from datetime import date
from pathlib import Path

import yfinance as yf

sys.path.insert(0, str(Path(__file__).parent))
from metrics import build

ROOT = Path(__file__).resolve().parent.parent


def pct(v):
    return None if v is None else round(v * 100, 2)


def fetch(code, policy, name=None):
    t = yf.Ticker(f"{code}.T")
    hist = t.history(period="6y", auto_adjust=False)  # 配当調整なしの実株価
    prices = [(i.strftime("%Y-%m-%d"), round(float(c), 2)) for i, c in hist["Close"].dropna().items()]
    divs = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in t.dividends.items() if v > 0]
    info = t.info or {}
    fin = []
    try:
        df = t.financials
        for col in df.columns:
            g = lambda k: (None if k not in df.index or df.at[k, col] != df.at[k, col] else float(df.at[k, col]))
            fin.append({"year": col.year, "revenue": g("Total Revenue"),
                        "op_income": g("Operating Income"), "net_income": g("Net Income"),
                        "eps": g("Diluted EPS")})
        fin.sort(key=lambda r: r["year"])
    except Exception as e:
        print(f"  financials skipped: {e}")
    return {
        "code": code, "name": name or info.get("longName") or info.get("shortName") or code,
        "sector": info.get("sector"), "policy": policy, "prices": prices, "dividends": divs,
        "fundamentals": {
            "per": info.get("trailingPE"), "pbr": info.get("priceToBook"),
            "roe": pct(info.get("returnOnEquity")), "payout": pct(info.get("payoutRatio")),
            "eps": info.get("trailingEps"), "op_margin": pct(info.get("operatingMargins")),
            "revenue_growth": pct(info.get("revenueGrowth")),
            "earnings_growth": pct(info.get("earningsGrowth")), "market_cap": info.get("marketCap"),
        },
        "financials": fin,
    }


def main():
    tickers = json.loads((ROOT / "tickers.json").read_text())
    stocks, failed = [], []
    for tk in tickers:
        try:
            print("fetch", tk["code"])
            stocks.append(build(fetch(tk["code"], tk.get("policy", ""), tk.get("name"))))
        except Exception as e:
            print("  FAILED", e)
            failed.append(tk["code"])
        time.sleep(1)
    if not stocks:
        sys.exit("no data fetched; keeping previous file")
    out = {"generated": date.today().isoformat(), "sample": False, "failed": failed, "stocks": stocks}
    (ROOT / "web/data/stocks.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"ok {len(stocks)} stocks, failed {failed}")


if __name__ == "__main__":
    main()
