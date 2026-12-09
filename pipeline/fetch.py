"""データ取得ジョブ: 候補を決め、取得・計算して public/data/stocks.json を出力する。
実行: python -m pipeline.fetch
"""
import sys
import time
from datetime import date

from . import screen
from .config import load_screening, load_tickers, write_dataset
from .metrics import build
from .relative import annotate
from .yahoo import fetch_retry


def candidates():
    """ウォッチ銘柄(tickers.json) + 利回りスクリーニング候補。"""
    watch = load_tickers()
    out = [dict(t, watch=True) for t in watch]
    cfg = load_screening()
    if not cfg.get("enabled"):
        return out
    try:
        uni = screen.load_universe(cfg["markets"])
        print(f"universe: {len(uni)} stocks")
        stats = screen.screen_stats([c for c, _, _ in uni])
        picked = screen.pick(stats, uni, cfg, {t["code"] for t in watch})
        by = {w: sum(p["reason"] == w for p in picked) for w in ("高利回り", "優良")}
        print(f"screened in: {len(picked)} (高利回り {by['高利回り']} / 優良 {by['優良']}; yield {cfg['min_yield']}-{cfg['max_yield']}%)")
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
    annotate(stocks)  # 業種内の相対評価(全銘柄が揃ってから)
    write_dataset(stocks, date.today(), sample=False, failed=failed)
    print(f"ok {len(stocks)} stocks, failed {failed}")


if __name__ == "__main__":
    main()
