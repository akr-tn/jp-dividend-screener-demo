"""保存済みの生データから、指定した銘柄の中身と判定を表示する(調査用。ネットワークには接続しない)。

    python -m pipeline.show 9433 8058

利回り・株価が正しいか、優良銘柄の判定の根拠(非減配・連続増配・警告)を確かめるときに使う。
"""
import sys
from datetime import date

from . import rawcache
from .config import RAW_PATH, load_screening, quality_criteria
from .metrics import build


def show(rec, fetched_on, qcfg):
    raw, tk = rec["raw"], rec["tk"]
    s = build(raw, fetched_on, quality=qcfg)
    m, sg = s["metrics"], s["signal"]
    print(f"\n===== {raw['code']} {raw.get('name')}  (sector={s.get('sector')} size={s.get('size')} style={s.get('style')} watch={tk.get('watch')}) =====")
    prices = raw["prices"]
    print(f"株価: 件数 {len(prices)}  期間 {prices[0][0]}〜{prices[-1][0]}  最終 {prices[-1][1]}  (build の price={m['price']} {m['price_date']})")
    print("直近24回の配当(日付, 1株。株式分割は調整済み):", [(d, v) for d, v in raw["dividends"][-24:]])
    print(f"配当 件数 {len(raw['dividends'])}  最初 {raw['dividends'][0] if raw['dividends'] else None}")
    print(f"利回り {m['yield']}%  TTM配当 {m['ttm_dividend']}  平均 {m['yield_avg']}%  買い時利回り {m['buy_yield']}%  買い時株価 {m['buy_price']}")
    print("年別の配当(年, 合計):", [(a['year'], a['dividend']) for a in s['annual_dividends']])
    c = quality_criteria(qcfg)
    print(f"連続増配 {m['increase_years']}年 / 非減配 {m['nocut_years']}年  (優良の基準: 増配{c['min_increase_years']}年以上・非減配{c['min_nocut_years']}年以上)")
    print(f"警告: {sg['warnings'] or 'なし'}")
    print(f"優良判定: {s['quality']}")
    print(f"スコア {sg['score']} (素点 {sg['raw_score']}) {sg['label']}  gate={sg['gate']}")
    f = raw["fundamentals"]
    print("Yahoo指標:", {k: f.get(k) for k in ("per", "pbr", "roe", "payout", "eps", "market_cap", "debt_to_equity", "fcf")})
    print("決算(年, 純利益, EPS):", [(x['year'], x['net_income'], x['eps']) for x in raw["financials"]])


def main(codes):
    cache = rawcache.load(RAW_PATH, today=date.today(), max_age_days=3650)
    if not cache:
        sys.exit("保存済みの生データがありません")
    print(f"生データ: 取得日 {cache['fetched_on']} / {len(cache['records'])}銘柄 / 失敗 {cache['failed']}")
    qcfg = load_screening().get("quality")
    by = {r["tk"]["code"]: r for r in cache["records"]}
    for code in codes:
        if code in by:
            show(by[code], cache["fetched_on"], qcfg)
        else:
            print(f"\n{code}: 生データにありません(取得対象外、または取得に失敗)")


if __name__ == "__main__":
    main(sys.argv[1:])
