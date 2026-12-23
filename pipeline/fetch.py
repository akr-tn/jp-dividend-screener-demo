"""データ取得ジョブ: 候補を決め、取得・計算して public/data/stocks.json を出力する。
実行: python -m pipeline.fetch
"""
import json
import os
import sys
import time
from collections import Counter
from datetime import date, timedelta

from . import breakdown, disclosure, etf, forecast, jpx_sector, notify, parallel, rawcache, reit, sample, screen, yahoo
from . import config
from .config import BREAKDOWN_PATH, DISCLOSURE_PATH, FORECAST_PATH, JPX_SECTOR_PATH, RAW_PATH, load_screening, load_tickers, now_jst, write_dataset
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
        qmax = (cfg.get("quality") or {}).get("max_yield", cfg["max_yield"])
        print(f"screened in: {len(picked)} (高利回り {by['高利回り']} / 優良 {by['優良']}; yield {cfg['min_yield']}-{cfg['max_yield']}%, 優良は上限 {'なし' if qmax is None else f'{qmax}%'})")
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


FULL_REFRESH_DAYS = 5   # 差分の更新(update)のとき、前の全取得からこの日数(暦日)たっていたら、全取得にする(平日の定期実行で、ほぼ週1回)


def resolve_mode(env=None):
    """"refresh"=全銘柄を取得し直す、"update"=差分の更新(保存済みの生データに、株価・配当・info だけを足す)、
    "reuse"=保存済みの生データから計算し直す。環境変数 FETCH_MODE。

    指定がなければ refresh(手元で実行したときは最新を取る)。更新ジョブは、定期実行で update、手動で選んだとおり、
    それ以外(main への反映)で reuse を指定する。
    """
    raw = (os.environ.get("FETCH_MODE", "") if env is None else env).strip().lower()
    return raw if raw in ("reuse", "update") else "refresh"


def fetch_raw(tk):
    return fetch_retry(tk["code"], tk.get("policy", ""), tk.get("name"), tk.get("sector"), tk.get("size"), tk.get("style"))


def refresh_raw(tickers):
    """全候補を取得する(ネットワーク。少し並列)。(records, failed) を返す。"""
    def one(tk):
        print("fetch", tk["code"])
        return {"tk": tk, "raw": fetch_raw(tk)}
    records, failed = [], []
    for tk, (ok, v) in zip(tickers, parallel.map_ordered(one, tickers)):
        if ok:
            records.append(v)
        else:
            print("  FAILED", v)
            failed.append(tk["code"])
    return records, failed


def refill_info(records):
    """info が空(時価総額がない)の銘柄だけ、認証をやり直したうえで、info だけを、もう一度取る(少し並列)。
    Yahooの認証(crumb)が一時的に無効になると、その間に取った銘柄の info が、例外ではなく、空で返るため。
    (新しい記録, 取り直す前に空だった数, 取り直しても空のままの銘柄のコード) を返す。"""
    todo = [r for r in records if yahoo.info_missing(r["raw"])]
    if not todo:
        return records, 0, []
    print(f"INFO EMPTY: {len(todo)} of {len(records)} stocks; retrying only their info after resetting the Yahoo auth")
    yahoo.reset_auth(force=True)
    fixed = {}
    for r, (ok, v) in zip(todo, parallel.map_ordered(lambda r: yahoo.refill_info(r["raw"]), todo, delay_scale=lambda ok, v: LIGHT_DELAY_SCALE)):
        if ok:
            fixed[r["tk"]["code"]] = v
        else:
            print(f"  info retry failed {r['tk']['code']}: {v}")
    out = [{**r, "raw": fixed.get(r["tk"]["code"], r["raw"])} for r in records]
    still = [r["tk"]["code"] for r in out if yahoo.info_missing(r["raw"])]
    return out, len(todo), still


def update_one(rec, today):
    """1銘柄の差分の更新。(結果の記録, 種類)を返す。種類: light(差分)・full(全部取り直し)。上場廃止などで株価が取れなければ NoDataError。"""
    tk, raw = rec["tk"], rec["raw"]
    if yahoo.needs_full(raw, today):
        return {"tk": tk, "raw": fetch_raw(tk)}, "full"
    try:
        return {"tk": tk, "raw": yahoo.light_update(raw, today)}, "light"
    except yahoo.NeedFull as e:
        print(f"  {tk['code']}: 全部取り直します({e})")
        return {"tk": tk, "raw": fetch_raw(tk)}, "full"


LIGHT_DELAY_SCALE = 0.25   # 差分の更新は、1銘柄のリクエストが約2回(全取得は約8回)。待ちを4分の1にして、毎秒のリクエストの数を、全取得と同じにする


def update_raw(records, today):
    """保存済みの記録に、差分の更新をかける(少し並列)。(新しい記録, 種類ごとの件数, 株価が取れず外す銘柄, 取れずに前回のままにした銘柄)を返す。
    取れずに前回のままにした銘柄は、次の更新で、また試す。株価が取れない(上場廃止など)銘柄は、一覧から外し、失敗に加える。"""
    out, counts, gone, stale = [], Counter(), [], []
    light_scale = lambda ok, v: LIGHT_DELAY_SCALE if ok and v[1] == "light" else 1.0   # 差分で済んだ銘柄だけ、短く待つ(全部取り直した銘柄・失敗は、1倍)
    for rec, (ok, v) in zip(records, parallel.map_ordered(lambda r: update_one(r, today), records, delay_scale=light_scale)):
        code = rec["tk"]["code"]
        if ok:
            out.append(v[0])
            counts[v[1]] += 1
        elif isinstance(v, yahoo.NoDataError):
            print(f"  GONE {code}: {v}")
            gone.append(code)
        else:
            print(f"  STALE {code} (kept the previous data): {v}")
            out.append(rec)
            stale.append(code)
    return out, counts, gone, stale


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


POLICY_KEYS = ("policy_type", "policy_target", "policy_source", "policy_checked")


def dividend_jump(raw: dict) -> float:
    """直近12か月の配当 ÷ その前の12か月。内訳を先に確かめたい順(特別配当が入っていそうな順)に並べるため"""
    today = date.fromisoformat(raw["prices"][-1][0]) if raw.get("prices") else date.today()
    lo, mid = ((today - timedelta(days=n)).isoformat() for n in (730, 365))
    now, before = sum(a for d, a in raw["dividends"] if d > mid), sum(a for d, a in raw["dividends"] if lo < d <= mid)
    return now / before if before else 0.0


def with_current_meta(rec):
    """生データに、今の tickers.json の銘柄名・配当方針・業種・規模・景気区分を反映する。"""
    tk, raw = rec["tk"], dict(rec["raw"])
    raw["name"] = tk.get("name") or raw.get("name")
    raw["policy"] = tk.get("policy", "")
    for k in POLICY_KEYS:                    # 配当方針の種類・目標・出典・確認日。外した項目が、古いまま残らないようにする
        raw.pop(k, None)
        if tk.get(k):
            raw[k] = tk[k]
    raw["sector"] = tk.get("sector") or raw.get("sector")
    raw["size"] = tk.get("size") or raw.get("size")
    raw["market"] = tk.get("market") or raw.get("market")   # プライム・スタンダード・グロース(JPXの一覧から)
    raw["style"] = tk.get("style")
    raw["watch"] = bool(tk.get("watch"))   # tickers.json に載せたウォッチ銘柄か(自動選定の銘柄は False)
    return raw


CLOSE_READY = "15:50"      # 東証の終値(15:30)が、Yahooに載るまでの遅れ(約20分)を足した時刻


def drop_intraday(records, started_at):
    """取引時間中に取った、その日の株価(途中の値)を外し、前の営業日の終値までにする。判定・通知・ライブ検証を、終値でそろえるため。
    GitHub の定期実行は、数時間遅れることがあり、朝の回が、場中(14時台など)に動く。started_at は、取得を始めた日本時間(ISO形式)。
    外した日の株価は、次の更新で、終値として入る。PER などの Yahoo の指標は、取得した時点の値のまま。"""
    day, at = started_at[:10], started_at[11:16]
    if at >= CLOSE_READY:
        return records
    return [{**r, "raw": {**r["raw"], "prices": r["raw"]["prices"][:-1]}}
            if len(r["raw"].get("prices") or []) > 1 and r["raw"]["prices"][-1][0] == day else r for r in records]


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
        return etf.run(refresh=resolve_mode() != "reuse")   # ETF・J-REITは少ないので、差分の更新のときも、全部取る
    except Exception as e:
        print(f"ETF FAILED (keeping the previous etfs.json): {e}")
        return False


def run_reit():
    """J-REITのデータを作る(株・ETFとは別のデータ)。失敗しても、株・ETFのデータは出す。キャッシュを保存すべきなら True。"""
    try:
        return reit.run(refresh=resolve_mode() != "reuse")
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
    mode, t0, today, started_at = resolve_mode(), time.monotonic(), date.today(), now_jst()
    etf_changed = run_etf() | run_reit()   # ETF・REITは数分で終わる。株の取得の前に済ませる(株の取得が途中で止まっても、出す)。| は、片方が失敗しても、もう片方を実行するため
    print(f"ETF/REIT done in {(time.monotonic() - t0) / 60:.1f} min")
    cache = rawcache.load(RAW_PATH) if mode in ("reuse", "update") else None
    if cache is not None and mode == "update" and (today - cache["full_on"]).days >= FULL_REFRESH_DAYS:
        print(f"FULL REFRESH due: the last full fetch was {cache['full_on']}")   # 週1回ほどは、全銘柄を取り直す(決算・自動選定の入れ替え)
        cache, mode = None, "refresh"
    if cache is not None:
        records, missing = reuse_raw(cache, load_tickers())
        failed, fetched_on, changed, full_on = list(dict.fromkeys(cache["failed"])), cache["fetched_on"], False, cache["full_on"]
        fetched_at = cache.get("fetched_at")   # 保存済みの生データを使うだけなら、取得した時刻のまま(再ビルドした時刻にしない)
        # 前回の取得で失敗した銘柄(上場廃止など)は、再計算のたびには取り直さない。取り直すのは、定期取得(全取得)のとき
        missing = [t for t in missing if t["code"] not in failed]
        if mode == "update":
            fetched_on, t1 = today, time.monotonic()
            records, counts, gone, stale = update_raw(records, fetched_on)
            failed, changed = list(dict.fromkeys(failed + gone)), True
            print(f"UPDATE: {counts['light']} light, {counts['full']} full, {len(gone)} gone, {len(stale)} kept as before "
                  f"(from raw cache of {cache['fetched_on']}, full fetch {full_on}) in {(time.monotonic() - t1) / 60:.1f} min")
        else:
            print(f"REUSE: {len(records)} stocks from raw cache of {fetched_on}" + (f", fetching {len(missing)} newly added" if missing else ""))
        if missing:
            added, new_failed = refresh_raw(missing)
            records += added
            failed = list(dict.fromkeys(failed + new_failed))
            changed = changed or bool(added)
    else:
        if mode in ("reuse", "update"):
            print("RAW CACHE MISS: falling back to full fetch")
        t1 = time.monotonic()
        records, failed = refresh_raw(candidates())
        fetched_on, changed, full_on = today, True, today
        fetched_at = None
        print(f"FULL FETCH: {len(records)} stocks in {(time.monotonic() - t1) / 60:.1f} min")
    if cache is None or mode == "update":      # ネットワークで取ったときだけ(保存済みの生データを、組み直すだけのときは、取らない)
        records, empty, still = refill_info(records)
        if empty:
            changed = changed or empty > len(still)
            print(f"INFO REFILL: {empty - len(still)} of {empty} recovered, {len(still)} still empty: {', '.join(still[:30])}{' ...' if len(still) > 30 else ''}")
        else:
            print(f"INFO OK: all {len(records)} stocks have info")
    if not records:
        set_output(save_cache=etf_changed)
        sys.exit("no data fetched; keeping previous file")
    if changed:
        records = drop_intraday(records, started_at)
        fetched_at = now_jst()   # 取得し終えた時刻(全取得は30分ほどかかるので、始めた時刻ではなく、終わった時刻)
        rawcache.save(RAW_PATH, records, failed, fetched_on, full_on, fetched_at)
    # 計算は取得日を基準にする(保存済みの生データを後日使っても、株価の日付と窓がずれないように)
    if cache is None or mode == "update":      # ネットワークで取るときだけ。保存済みの生データを組み直すだけ(main への反映のたびの reuse)では、取りに行かない
        notes: dict = {}
        try:   # 会社予想の配当(決算短信)。計算の前に、新しい分を足す。取れなくても、前回の分で計算する(更新は止めない)
            r = forecast.update(FORECAST_PATH, {x["tk"]["code"] for x in records}, fetched_on, notes=notes)
            print(f"INFO FORECAST: {r}")
        except Exception as e:   # noqa: BLE001
            print(f"WARN FORECAST: skipped ({type(e).__name__}: {e})")
        try:   # 普通配当・特別配当の内訳。いま読んだ短信の分と、まだ記録のない銘柄の分(少しずつ)
            print(f"INFO BREAKDOWN: {breakdown.update(BREAKDOWN_PATH, notes, [x['tk']['code'] for x in sorted(records, key=dividend_jump, reverse=True)], fetched_on)}")
        except Exception as e:   # noqa: BLE001
            print(f"WARN BREAKDOWN: skipped ({type(e).__name__}: {e})")
    else:
        print("INFO FORECAST: reuse なので、取り込みはしない(保存済みのファイルで計算)")
    fcs, results = forecast.load(FORECAST_PATH), forecast.load_earnings(FORECAST_PATH)
    parts = breakdown.load(BREAKDOWN_PATH)
    stocks = [build({**with_current_meta(r), "div_forecast": fcs.get(r["tk"]["code"]), "earnings": results.get(r["tk"]["code"]), "div_breakdown": parts.get(r["tk"]["code"])}, fetched_on, quality=quality) for r in records]
    annotate(stocks, jpx_sector.get_baseline(JPX_SECTOR_PATH))  # 業種内の相対評価(全銘柄が揃ってから。基準は東証の業種別PER・PBR。取れなければ前回の値か、取得銘柄どうしの中央値)
    write_dataset(stocks, fetched_on, sample=False, failed=failed, quality=quality, generated_at=fetched_at, track_changes=changed)
    try:   # 配当の発表(適時開示)。取れなくても、更新は止めない
        r = disclosure.update(DISCLOSURE_PATH, {s["code"] for s in stocks}, fetched_on)
        print(f"INFO DISCLOSURE: {r}")
        if changed and r.get("written"):      # 減配・無配の発表は、2営業日を待たずに知らせる(pipeline/notify.py)
            state = notify.load(config.NOTIFY_STATE_PATH)
            notify.queue_disclosures(state, json.loads(DISCLOSURE_PATH.read_text())["items"], stocks, now_jst()[:10])
            notify.save(config.NOTIFY_STATE_PATH, state)
    except Exception as e:   # noqa: BLE001
        print(f"WARN DISCLOSURE: skipped ({type(e).__name__}: {e})")
    set_output(save_cache=changed or etf_changed)
    print(f"ok {len(stocks)} stocks, failed {failed} (total {(time.monotonic() - t0) / 60:.1f} min)")


if __name__ == "__main__":
    main()
