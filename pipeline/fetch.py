"""データ取得ジョブ: 候補を決め、取得・計算して public/data/stocks.json を出力する。
実行: python -m pipeline.fetch
"""
import os
import sys
import time
from datetime import date

from . import etf, rawcache, reit, sample, screen
from .config import RAW_PATH, load_screening, load_tickers, write_dataset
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
    try:
        markets = screen.load_markets()   # 市場区分(プライム・スタンダード・グロース)。取れなくても、他の項目には影響しない
    except Exception as e:
        markets = {}
        print(f"MARKETS FAILED (市場区分なし): {e}")
    with_market = lambda t: {**t, "market": markets[t["code"]]} if t["code"] in markets else t
    # ウォッチ銘柄にも、JPXの業種(日本語33業種)と規模区分を付ける。銘柄名・配当方針は tickers.json を優先
    out = [with_market({**t, "watch": True, **{k: v for k, v in meta.get(t["code"], {}).items() if k in ("sector", "size") and v}})
           for t in watch]
    if not cfg.get("enabled") or not uni:
        return out
    try:
        stats = screen.screen_stats([c for c, *_ in uni])
        picked = screen.pick(stats, uni, cfg, {t["code"] for t in watch})
        by = {w: sum(p["reason"] == w for p in picked) for w in ("高利回り", "優良")}
        print(f"screened in: {len(picked)} (高利回り {by['高利回り']} / 優良 {by['優良']}; yield {cfg['min_yield']}-{cfg['max_yield']}%)")
        out += [with_market(p) for p in picked]
    except Exception as e:
        print(f"SCREENING FAILED, watchlist only: {e}")
    return out


def resolve_mock(cfg, env=None):
    """モックデータを使うか。環境変数 USE_MOCK(true/false)が優先、それ以外(空など)は screening.json の use_mock に従う。"""
    raw = (os.environ.get("USE_MOCK", "") if env is None else env).strip().lower()
    if raw in ("true", "1", "yes"):
        return True
    if raw in ("false", "0", "no"):
        return False
    return bool(cfg.get("use_mock"))


def resolve_mode(env=None):
    """"refresh"=全銘柄を取得し直す、"reuse"=保存済みの生データから計算し直す。環境変数 FETCH_MODE。

    指定がなければ refresh(手元で実行したときは最新を取る)。更新ジョブは、定期実行と手動の再取得で refresh、
    それ以外(main への反映)で reuse を指定する。
    """
    raw = (os.environ.get("FETCH_MODE", "") if env is None else env).strip().lower()
    return "reuse" if raw == "reuse" else "refresh"


def fetch_raw(tk):
    return fetch_retry(tk["code"], tk.get("policy", ""), tk.get("name"), tk.get("sector"), tk.get("size"), tk.get("style"))


def refresh_raw(tickers):
    """全候補を取得する(ネットワーク)。(records, failed) を返す。"""
    records, failed = [], []
    for tk in tickers:
        try:
            print("fetch", tk["code"])
            records.append({"tk": tk, "raw": fetch_raw(tk)})
        except Exception as e:
            print("  FAILED", e)
            failed.append(tk["code"])
        time.sleep(1.5)
    return records, failed


def reuse_raw(cache, watch):
    """保存済みの生データを、現在の tickers.json に合わせる。(records, 取得が必要な追加銘柄)を返す。

    - ウォッチ銘柄: 銘柄名・配当方針・景気区分などは今の tickers.json を使う(取得し直さない)。
    - tickers.json から外されたウォッチ銘柄は除く。新しく足された銘柄は「取得が必要」として返す。
    - 自動選定の銘柄は、保存時のまま(次の定期取得で入れ替わる)。ウォッチ銘柄に加わった分は、ウォッチ側を優先する。
    """
    # 株価が空の記録(旧版で保存されたもの)は使わない。ウォッチ銘柄なら「取得が必要」に戻し、取り直す
    by_code = {r["tk"]["code"]: r for r in cache["records"] if r["raw"].get("prices")}
    watch_codes = {t["code"] for t in watch}
    records, missing = [], []
    for t in watch:
        r = by_code.get(t["code"])
        if r:
            records.append({"tk": {**r["tk"], **t, "watch": True}, "raw": r["raw"]})
        else:
            missing.append({**t, "watch": True})
    records += [r for r in by_code.values() if not r["tk"].get("watch") and r["tk"]["code"] not in watch_codes]
    return records, missing


def with_current_meta(rec):
    """生データに、今の tickers.json の銘柄名・配当方針・業種・規模・景気区分を反映する。"""
    tk, raw = rec["tk"], dict(rec["raw"])
    raw["name"] = tk.get("name") or raw.get("name")
    raw["policy"] = tk.get("policy", "")
    raw["sector"] = tk.get("sector") or raw.get("sector")
    raw["size"] = tk.get("size") or raw.get("size")
    raw["market"] = tk.get("market") or raw.get("market")   # プライム・スタンダード・グロース(JPXの一覧から)
    raw["style"] = tk.get("style")
    raw["watch"] = bool(tk.get("watch"))   # tickers.json に載せたウォッチ銘柄か(自動選定の銘柄は False)
    return raw


def set_output(**kv):
    """GitHub Actions のステップ出力に書く(Actions 以外では何もしない)。"""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            for k, v in kv.items():
                f.write(f"{k}={str(v).lower()}\n")


def run_etf():
    """米国ETFのデータを作る(株とは別のデータ)。失敗しても、株のデータは出す。キャッシュを保存すべきなら True。"""
    try:
        return etf.run(refresh=resolve_mode() == "refresh")
    except Exception as e:
        print(f"ETF FAILED (keeping the previous etfs.json): {e}")
        return False


def run_reit():
    """J-REITのデータを作る(株・ETFとは別のデータ)。失敗しても、株・ETFのデータは出す。キャッシュを保存すべきなら True。"""
    try:
        return reit.run(refresh=resolve_mode() == "refresh")
    except Exception as e:
        print(f"REIT FAILED (keeping the previous reits.json): {e}")
        return False


def main():
    cfg = load_screening()
    if resolve_mock(cfg):
        # 動作確認用: JPX・Yahooへは接続せず、合成のサンプルデータで画面と公開だけを確認する(1分ほどで終わる)
        print("MOCK MODE: skipping JPX/Yahoo fetch; using synthetic sample data")
        sample.main(mock=True)
        etf.main(mock=True)
        reit.main(mock=True)
        return
    quality = cfg.get("quality")
    etf_changed = run_etf() | run_reit()   # ETF・REITは数分で終わる。株の取得の前に済ませる(株の取得が途中で止まっても、出す)。| は、片方が失敗しても、もう片方を実行するため
    cache = rawcache.load(RAW_PATH) if resolve_mode() == "reuse" else None
    if cache is not None:
        records, missing = reuse_raw(cache, load_tickers())
        failed, fetched_on, changed = list(dict.fromkeys(cache["failed"])), cache["fetched_on"], False
        # 前回の取得で失敗した銘柄(上場廃止など)は、再計算のたびには取り直さない。取り直すのは、定期取得(全取得)のとき
        missing = [t for t in missing if t["code"] not in failed]
        print(f"REUSE: {len(records)} stocks from raw cache of {fetched_on}"
              + (f", fetching {len(missing)} newly added" if missing else ""))
        if missing:
            added, new_failed = refresh_raw(missing)
            records += added
            failed = list(dict.fromkeys(failed + new_failed))
            changed = bool(added)
    else:
        if resolve_mode() == "reuse":
            print("RAW CACHE MISS: falling back to full fetch")
        records, failed = refresh_raw(candidates())
        fetched_on, changed = date.today(), True
    if not records:
        set_output(save_cache=etf_changed)
        sys.exit("no data fetched; keeping previous file")
    if changed:
        rawcache.save(RAW_PATH, records, failed, fetched_on)
    # 計算は取得日を基準にする(保存済みの生データを後日使っても、株価の日付と窓がずれないように)
    stocks = [build(with_current_meta(r), fetched_on, quality=quality) for r in records]
    annotate(stocks)  # 業種内の相対評価(全銘柄が揃ってから)
    write_dataset(stocks, fetched_on, sample=False, failed=failed, quality=quality)
    set_output(save_cache=changed or etf_changed)
    print(f"ok {len(stocks)} stocks, failed {failed}")


if __name__ == "__main__":
    main()
