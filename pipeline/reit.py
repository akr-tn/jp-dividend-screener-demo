"""J-REIT(東証に上場する不動産投資信託・インフラファンド)のデータ取得・計算。

銘柄は、JPXの上場銘柄一覧の「REIT・ベンチャーファンド・カントリーファンド・インフラファンド」から取る。
reits.json の extras には、一覧に載らないもの(東証REIT指数連動ETFの1343など)を書く。
株(日本株)とは別のデータ・別の画面。決算(PER・ROEなど)ではなく、分配金・利回りの推移で見るので、総合スコアや優良の判定は付けない。
計算は、米国ETF(etf.py)と同じ(円建てなので、為替はない)。REITに固有の、時価総額・PBRを加える。
実行: python -m pipeline.reit(取得して出力)/ python -m pipeline.reit --sample(合成サンプル)
"""
import random
import sys
import time
from datetime import date, timedelta

from . import config, etf, rawcache

# Yahooの info から残す項目。longBusinessSummary は、運用の概要(英語)
INFO_KEYS = ("longName", "shortName", "industry", "currency", "marketCap", "priceToBook", "trailingPE", "navPrice", "totalAssets",
             "longBusinessSummary", "beta")

# Yahooの業種(REIT - Office など) → 画面のグループ。上から順に、含まれていれば当てはめる
INDUSTRY_GROUPS = (("office", "オフィス"), ("residential", "住宅"), ("industrial", "物流・産業"), ("retail", "商業・生活"),
                   ("hotel", "ホテル・複合"), ("diversified", "ホテル・複合"), ("healthcare", "ヘルスケア"))
OTHER_GROUP = "インフラ・その他"


def group_of(industry):
    low = (industry or "").lower()
    return next((g for key, g in INDUSTRY_GROUPS if key in low), OTHER_GROUP)


def yahoo_symbol(code):
    return f"{code}.T"


def fetch(code, meta):
    """1銘柄分の生データ(ネットワーク)。株価が取れなければ例外。ETFと同じ取り方で、ファンドの情報(組入など)は取らない。"""
    raw = etf.fetch(yahoo_symbol(code), meta, info_keys=INFO_KEYS, with_fund=False)
    raw["fund"]["description"] = (raw["info"].get("longBusinessSummary") or None)
    return raw


def fetch_retry(code, meta, tries=3):
    for n in range(tries):
        try:
            return fetch(code, meta)
        except Exception as e:
            print(f"  retry {code} ({n + 1}/{tries}): {e}")
            time.sleep(5 * (n + 1))
    raise RuntimeError(f"{code}: gave up")


def build(raw, today=None):
    """etf.build(円建て・為替なし)に、REITの項目(時価総額・PBR・PER・グループ)を加える。"""
    meta, info = raw["meta"], raw.get("info") or {}
    out = etf.build({**raw, "symbol": meta["code"]}, today)
    out["symbol"] = meta["code"]
    out["name"] = meta["name"]
    out["category"] = info.get("industry")
    out["group"] = meta.get("group") or group_of(info.get("industry"))
    m = out["metrics"]
    m["market_cap"] = etf._num(info.get("marketCap")) or m.get("aum")   # REITは時価総額。1343のようなETFは、純資産
    m["aum"] = None
    m["pbr"] = None if etf._num(info.get("priceToBook")) is None else round(etf._num(info["priceToBook"]), 2)
    m["per"] = None if etf._num(info.get("trailingPE")) is None else round(etf._num(info["trailingPE"]), 1)
    return out


# ---------- 取得と出力 ----------

def universe(extras):
    """JPXの一覧のREIT + extras。[{code, name, group?}]。extras と同じコードは、extras を優先する。"""
    listed = [{"code": c, "name": n, "src": "jpx"} for c, n in screen_reits()]
    ex = [{"code": e["symbol"], "name": e["name"], "group": e.get("group"), "src": "extra"} for e in extras]
    skip = {e["code"] for e in ex}
    return [r for r in listed if r["code"] not in skip] + ex


def screen_reits():
    from .screen import load_reit_universe
    return load_reit_universe()


def refresh_raw(tickers):
    records, failed = [], []
    for t in tickers:
        try:
            print("fetch", t["code"])
            records.append({"tk": dict(t), "raw": fetch_retry(t["code"], t)})
        except Exception as ex:
            print("  FAILED", ex)
            failed.append(t["code"])
        time.sleep(1.5)
    return records, failed


def run(refresh: bool, today=None):
    """J-REITのデータを作って出力する。(取得した=キャッシュを保存すべき)かどうかを返す。失敗しても、株のデータには影響させない。"""
    cfg = config.load_reits()
    extras = cfg["extras"]
    cache = None if refresh else rawcache.load(config.REIT_RAW_PATH)
    ex = [{"code": e["symbol"], "name": e["name"], "group": e.get("group"), "src": "extra"} for e in extras]
    if cache is not None:
        # 一覧(銘柄)は、保存済みのものを使う。JPXの一覧を取り直すのは、全取得のときだけ。extras は、今の reits.json に合わせる
        by = {r["tk"]["code"]: r for r in cache["records"] if r["raw"].get("prices")}
        listed = [r["tk"] for r in cache["records"] if r["tk"].get("src") == "jpx"]
        tickers = [t for t in listed if t["code"] not in {e["code"] for e in ex}] + ex
        failed = [c for c in dict.fromkeys(cache["failed"]) if any(t["code"] == c for t in tickers)]
        records, missing = [], []
        for t in tickers:
            r = by.get(t["code"])
            if r:
                records.append({"tk": t, "raw": {**r["raw"], "meta": t}})   # 名前・グループは、今の設定を使う
            elif t["code"] not in failed:
                missing.append(t)
        fetched_on, changed = cache["fetched_on"], False
        print(f"REIT REUSE: {len(records)} from raw cache of {fetched_on}" + (f", fetching {len(missing)} newly added" if missing else ""))
        if missing:
            added, new_failed = refresh_raw(missing)
            records += added
            failed = list(dict.fromkeys(failed + new_failed))
            changed = bool(added)
    else:
        if not refresh:
            print("REIT RAW CACHE MISS: full fetch")
        records, failed = refresh_raw(universe(extras))
        fetched_on, changed = date.today(), True
    if not records:
        print("REIT: no data fetched; keeping previous file")
        return False
    if changed:
        rawcache.save(config.REIT_RAW_PATH, records, failed, fetched_on)
    out = sorted((build(r["raw"], fetched_on) for r in records), key=lambda x: x["symbol"])
    config.write_reit_dataset(out, fetched_on, sample=False, failed=failed, groups=cfg["groups"])
    print(f"REIT ok {len(out)}, failed {failed}")
    return changed


# ---------- 合成サンプル(動作確認用) ----------

SAMPLE = (("オフィス", ("日本ビルド", "東京オフィス", "大手町", "丸の内")), ("住宅", ("日本レジデンス", "アーバン住宅", "コンフォート住宅")),
          ("物流・産業", ("日本ロジスティクス", "グローバル物流", "産業ファンド")), ("商業・生活", ("ショッピング", "リテール")),
          ("ホテル・複合", ("ホテルジャパン", "総合ファンド")), ("ヘルスケア", ("ヘルスケア",)), ("インフラ・その他", ("ソーラーインフラ",)))


def gen(code, meta, today):
    """etf.gen の合成データを、REIT(円建て・株価は数万〜数十万円、年2回の分配)に直す。"""
    raw = etf.gen(yahoo_symbol(code), meta, today)
    rnd = random.Random(code)
    scale = rnd.uniform(500, 1500)
    raw["prices"] = [(d, round(p * scale, 0)) for d, p in raw["prices"]]
    raw["adj"] = [(d, round(p * scale, 0)) for d, p in raw["adj"]]
    raw["dividends"] = [(d, round(v * scale * 2, 0)) for (d, v) in raw["dividends"] if d[5:7] in ("06", "12")]
    price = raw["prices"][-1][1]
    raw["avg_turnover"] = rnd.uniform(1e8, 3e9)
    raw["info"] = {"longName": f"{meta['name']} (synthetic sample)", "industry": "REIT - Sample", "currency": "JPY",
                   "marketCap": rnd.uniform(5e10, 1e12), "priceToBook": round(rnd.uniform(0.8, 1.8), 2), "trailingPE": round(rnd.uniform(14, 28), 1),
                   "navPrice": None, "totalAssets": None, "longBusinessSummary": "This is a synthetic sample REIT used only to check the screen. It does not describe a real investment corporation.",
                   "beta": round(rnd.uniform(0.3, 0.9), 2)}
    raw["fund"] = {"top": [], "sectors": {}, "stock_pct": None, "turnover_ratio": None, "description": raw["info"]["longBusinessSummary"]}
    raw["symbol"] = yahoo_symbol(code)
    return raw


def main(mock=False):
    """合成のサンプルデータを出力する。mock=True は更新ジョブの動作確認用(画面に「モック」の帯を出す)。"""
    today = date.today()
    cfg = config.load_reits()
    metas, n = [], 8950
    for group, names in SAMPLE:
        for name in names:
            n += 1
            metas.append({"code": str(n), "name": f"{name}投資法人", "group": group})
    metas.append({"code": cfg["extras"][0]["symbol"], "name": cfg["extras"][0]["name"], "group": cfg["extras"][0]["group"]})
    out = [build(gen(m["code"], m, today), today) for m in metas]
    config.write_reit_dataset(sorted(out, key=lambda x: x["symbol"]), today, sample=True, failed=[], groups=cfg["groups"], mock=mock)
    print("reit sample", len(out))


if __name__ == "__main__":
    if "--sample" in sys.argv:
        main()
    else:
        run(refresh=True)
