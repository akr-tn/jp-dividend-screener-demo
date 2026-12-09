"""データ取得ジョブ: 候補を決め、取得・計算して public/data/stocks.json を出力する。
実行: python -m pipeline.fetch
"""
import os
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
    cfg = load_screening()
    uni, meta = [], {}
    try:
        uni = screen.load_universe(cfg["markets"])
        meta = screen.universe_meta(uni)
        print(f"universe: {len(uni)} stocks")
    except Exception as e:
        print(f"UNIVERSE FAILED (sector/size fall back to Yahoo / market cap): {e}")
    # ウォッチ銘柄にも、JPXの業種(日本語33業種)と規模区分を付ける。銘柄名・配当方針は tickers.json を優先
    out = [{**t, "watch": True, **{k: v for k, v in meta.get(t["code"], {}).items() if k in ("sector", "size") and v}}
           for t in watch]
    if not cfg.get("enabled") or not uni:
        return out
    try:
        stats = screen.screen_stats([c for c, *_ in uni])
        picked = screen.pick(stats, uni, cfg, {t["code"] for t in watch})
        by = {w: sum(p["reason"] == w for p in picked) for w in ("高利回り", "優良")}
        print(f"screened in: {len(picked)} (高利回り {by['高利回り']} / 優良 {by['優良']}; yield {cfg['min_yield']}-{cfg['max_yield']}%)")
        out += picked
    except Exception as e:
        print(f"SCREENING FAILED, watchlist only: {e}")
    return out


def resolve_limit(cfg, env=None):
    """取得する銘柄数の上限(試験用)。環境変数 FETCH_LIMIT が優先(空=設定を使う、0=制限なし)、なければ screening.json の fetch_limit。

    制限しないときは None。数字でない値や負の値は制限なしとして扱う。
    """
    raw = os.environ.get("FETCH_LIMIT", "") if env is None else env
    value = raw.strip() if raw and raw.strip() else cfg.get("fetch_limit")
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def apply_limit(tickers, n):
    """n銘柄に絞る。ウォッチ銘柄と自動選定の銘柄を半々にし、自動選定は枠(高利回り・優良)を交互に混ぜる。

    どちらかが足りなければ、もう一方で埋める。新機能を一通り試せるようにするための絞り方。
    """
    watch = [t for t in tickers if t.get("watch")]
    by_reason = {}
    for t in tickers:
        if not t.get("watch"):
            by_reason.setdefault(t.get("reason"), []).append(t)
    mixed = []
    for i in range(max((len(v) for v in by_reason.values()), default=0)):
        mixed += [v[i] for v in by_reason.values() if i < len(v)]
    n_watch = min(len(watch), (n + 1) // 2)
    n_other = min(len(mixed), n - n_watch)
    n_watch = min(len(watch), n - n_other)     # 自動選定が足りなければ、ウォッチ銘柄で埋める
    return watch[:n_watch] + mixed[:n_other]


def main():
    cfg = load_screening()
    tickers = candidates()
    limit = resolve_limit(cfg)
    if limit:
        print(f"TEST MODE: limiting detail fetch to {limit} of {len(tickers)} candidates")
        tickers = apply_limit(tickers, limit)
    quality = cfg.get("quality")
    stocks, failed = [], []
    for tk in tickers:
        try:
            print("fetch", tk["code"])
            stocks.append(build(fetch_retry(tk["code"], tk.get("policy", ""), tk.get("name"), tk.get("sector"),
                                       tk.get("size"), tk.get("style")), quality=quality))
        except Exception as e:
            print("  FAILED", e)
            failed.append(tk["code"])
        time.sleep(1.5)
    if not stocks:
        sys.exit("no data fetched; keeping previous file")
    annotate(stocks)  # 業種内の相対評価(全銘柄が揃ってから)
    write_dataset(stocks, date.today(), sample=False, failed=failed, quality=quality, limit=limit)
    print(f"ok {len(stocks)} stocks, failed {failed}")


if __name__ == "__main__":
    main()
