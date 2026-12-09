"""yfinance(無料)で取得し web/data/stocks.json を生成する。GitHub Actions で毎日実行。"""
import json, sys, time
from datetime import date
from pathlib import Path

import yfinance as yf

sys.path.insert(0, str(Path(__file__).parent))
from metrics import build
import screen

ROOT = Path(__file__).resolve().parent.parent


def pct(v):
    return None if v is None else round(v * 100, 2)


def fetch(code, policy, name=None, sector=None):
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
        "sector": sector or info.get("sector"), "policy": policy, "prices": prices, "dividends": divs,
        "fundamentals": {
            "per": info.get("trailingPE"), "pbr": info.get("priceToBook"),
            "roe": pct(info.get("returnOnEquity")), "payout": pct(info.get("payoutRatio")),
            "eps": info.get("trailingEps"), "op_margin": pct(info.get("operatingMargins")),
            "revenue_growth": pct(info.get("revenueGrowth")),
            "earnings_growth": pct(info.get("earningsGrowth")), "market_cap": info.get("marketCap"),
        },
        "financials": fin,
    }


def fetch_retry(code, policy, name, sector, tries=3):
    for n in range(tries):
        try:
            return fetch(code, policy, name, sector)
        except Exception as e:
            print(f"  retry {code} ({n + 1}/{tries}): {e}")
            time.sleep(5 * (n + 1))
    raise RuntimeError(f"{code}: gave up")


def candidates():
    """ウォッチ銘柄(tickers.json) + 利回りスクリーニング候補。"""
    watch = json.loads((ROOT / "tickers.json").read_text())
    out = [dict(t, watch=True) for t in watch]
    cfg = json.loads((ROOT / "screening.json").read_text())
    if not cfg.get("enabled"):
        return out
    try:
        uni = screen.load_universe(cfg["markets"])
        print(f"universe: {len(uni)} stocks")
        ys = screen.screen_yields([c for c, _, _ in uni])
        picked = screen.pick(ys, uni, cfg, {t["code"] for t in watch})
        print(f"screened in: {len(picked)} (yield {cfg['min_yield']}-{cfg['max_yield']}%)")
        out += picked
    except Exception as e:
        print(f"SCREENING FAILED, watchlist only: {e}")
    return out


def main():
    tickers = candidates()
    stocks, failed = [], []
    for tk in tickers:
        try:
            print("fetch", tk["code"])
            stocks.append(build(fetch_retry(tk["code"], tk.get("policy", ""), tk.get("name"), tk.get("sector"))))
        except Exception as e:
            print("  FAILED", e)
            failed.append(tk["code"])
        time.sleep(1.5)
    if not stocks:
        sys.exit("no data fetched; keeping previous file")
    out = {"generated": date.today().isoformat(), "sample": False, "failed": failed, "stocks": stocks}
    (ROOT / "public/data/stocks.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"ok {len(stocks)} stocks, failed {failed}")


if __name__ == "__main__":
    main()
