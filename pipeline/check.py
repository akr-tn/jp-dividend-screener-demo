"""指定した銘柄が、スクリーニングで選ばれるか・選ばれない理由を表示する(調査用。Yahoo に接続するので、Actions で動かす)。

    python -m pipeline.check 1835 2001 4063

本番のスクリーニング(pipeline/screen.py)と同じ取得・同じ計算で、利回り・連続増配・非減配年数を出し、
高利回り枠・優良枠の条件を、1つずつ照らし合わせる。あわせて、全期間の配当履歴で数えた年数も出す
(スクリーニングは直近11年分だけを見るため、年数が短く出て、優良枠から漏れていないかを確かめる)。
"""
import sys
from datetime import date

import yfinance as yf

from . import screen
from .config import load_screening
from .metrics import annual_dividends, best_streaks, streaks


def judge(st, cfg):
    """スクリーニング用の指標 st から、各枠の判定と理由を返す。[(枠名, 通るか, 理由)]。"""
    lo, hi = cfg["min_yield"], cfg["max_yield"]
    y = st["yield"]
    mn = cfg.get("min_nocut_years", 0)
    why = []
    if not (lo <= y <= hi):
        why.append(f"利回り {y:.2f}% (条件 {lo}〜{hi}%)")
    if st["nocut_years"] < mn:
        why.append(f"非減配 {st['nocut_years']}年 (条件 {mn}年以上)")
    out = [("高利回り枠", not why, "すべて満たす" if not why else " / ".join(why))]
    q = cfg.get("quality") or {}
    if q.get("enabled"):
        why = []
        if not (q["min_yield"] <= y <= hi):
            why.append(f"利回り {y:.2f}% (条件 {q['min_yield']}〜{hi}%)")
        if st["nocut_years"] < q["min_nocut_years"]:
            why.append(f"非減配 {st['nocut_years']}年 (条件 {q['min_nocut_years']}年以上)")
        tv = st.get("turnover")
        if tv is not None and tv < q.get("min_turnover_man", 0) * 1e4:
            why.append(f"売買代金 {tv / 1e4:,.0f}万円 (条件 {q['min_turnover_man']:,.0f}万円以上)")
        if st["increase_years"] < q.get("min_increase_years", 0):
            why.append(f"連続増配 {st['increase_years']}年 (条件 {q['min_increase_years']}年以上)")
        out.append(("優良枠", not why, "すべて満たす" if not why else " / ".join(why)))
    return out


def divs_of(d):
    div = d["Dividends"].fillna(0)
    return [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in div[div > 0].items()]


def report(code, d11, dmax, cfg, today, meta):
    print(f"\n===== {code} {meta.get('name', '(JPXの一覧にない)')} =====")
    print(f"JPX一覧: {'あり' if meta else 'なし(市場区分・ETF/REIT等で除外された可能性)'}"
          + (f"  業種={meta.get('sector')} 規模={meta.get('size')}" if meta else ""))
    if d11 is None or d11["Close"].dropna().empty:
        print("取得結果: 株価が取れませんでした(上場廃止・コード違い・取得失敗)")
        return
    st = screen.stats_from_frame(d11, today)
    close = d11["Close"].dropna()
    divs = divs_of(d11)
    print(f"取得(11年): 株価 {len(close)}件 {close.index[0].date()}〜{close.index[-1].date()} 最終 {close.iloc[-1]:.1f}円 / 配当 {len(divs)}回")
    print("直近の配当:", divs[-8:])
    if st is None:
        print("→ 選ばれない: 直近1年の配当がない(または株価が不正)")
        return
    print(f"利回り {st['yield']:.2f}% (直近12か月の配当 {st['ttm']:.2f}円 / 株価 {st['price']:.1f}円)")
    print(f"連続増配 {st['increase_years']}年 / 非減配 {st['nocut_years']}年 (11年分・12通りの決算月の最大)")
    for m in range(1, 13):
        a = annual_dividends(divs, today, m)
        i, n = streaks(a)
        if (i, n) == (st["increase_years"], st["nocut_years"]) or m in (3, 12):
            print(f"  決算月{m:>2}: 増配{i} 非減配{n}  年別 {list(a.items())[-12:]}")
    verdicts = judge(st, cfg)
    for name, ok, why in verdicts:
        print(f"  {name}: {'通る' if ok else '通らない'} - {why}")
    print("→ " + ("選ばれる見込み(上位の件数で、足切りされる場合を除く)" if any(ok for _, ok, _ in verdicts) else "選ばれない"))
    if dmax is not None and not dmax["Close"].dropna().empty:
        full = divs_of(dmax)
        i, n = best_streaks(full, today)
        print(f"参考: 全期間({len(full)}回、最初 {full[0] if full else None})で数えると 連続増配 {i}年 / 非減配 {n}年")


def batch_check(codes, cfg, today):
    """本番と同じ「150銘柄ずつの一括取得」で、指定した銘柄が取れるかを確かめる。

    一括取得では、取れなかった銘柄が、通知なしに外れる。指定した銘柄を含む150銘柄のかたまりを、
    本番と同じ順序・同じ関数(screen_stats)で取り直して、指定した銘柄が残るか、かたまりの中で、いくつ外れるかを出す。
    """
    uni = screen.load_universe(cfg["markets"])
    allc = [c for c, *_ in uni]
    size = 150
    idx = sorted({allc.index(c) // size for c in codes if c in allc})
    for b in idx:
        chunk = allc[b * size:(b + 1) * size]
        stats = screen.screen_stats(chunk, batch=size, pause=0, today=today)
        picked = screen.pick(stats, uni, cfg)
        pset = {p["code"] for p in picked}
        print(f"\n--- かたまり {b} ({b * size}〜{b * size + len(chunk) - 1}番目、{len(chunk)}銘柄): 取れた {len(stats)} / 選ばれた {len(pset)} ---")
        for c in codes:
            if c in chunk:
                st = stats.get(c)
                print(f"  {c}: " + ("取れず(通知なしに外れる)" if st is None else
                      f"取れた 利回り{st['yield']:.2f}% 増配{st['increase_years']} 非減配{st['nocut_years']} → {'選ばれる' if c in pset else '選ばれない'}"))


def full_check(codes, cfg, today):
    """本番と同じ全銘柄のスクリーニング(約20分)を行い、上限(max_stocks)の足切りと、指定した銘柄の扱いを出す。"""
    uni = screen.load_universe(cfg["markets"])
    stats = screen.screen_stats([c for c, *_ in uni], today=today)
    lo, hi = cfg["min_yield"], cfg["max_yield"]
    mn = cfg.get("min_nocut_years", 0)
    pool = sorted((c for c, st in stats.items() if lo <= st["yield"] <= hi and st["nocut_years"] >= mn),
                  key=lambda c: -stats[c]["yield"])
    cap = cfg["max_stocks"]
    print(f"\n取れた銘柄 {len(stats)} / 全 {len(uni)}")
    print(f"高利回り枠の候補(利回り {lo}〜{hi}%・非減配{mn}年以上): {len(pool)}銘柄 → 上限 {cap} で足切り")
    if len(pool) > cap:
        print(f"  足切りの利回り: {stats[pool[cap - 1]]['yield']:.2f}%(これ未満は、上限で外れる。{len(pool) - cap}銘柄が外れる)")
    q = cfg.get("quality") or {}
    taken = set(pool[:cap])
    qpool = [c for c, st in stats.items() if c not in taken and q["min_yield"] <= st["yield"] <= hi
             and st["nocut_years"] >= q["min_nocut_years"] and st["increase_years"] >= q.get("min_increase_years", 0)
             and (st.get("turnover") is None or st["turnover"] >= q.get("min_turnover_man", 0) * 1e4)]
    print(f"優良枠の候補: {len(qpool)}銘柄 → 上限 {q['max_stocks']} で足切り")
    picked = screen.pick(stats, uni, cfg)
    by = {c["code"]: c["reason"] for c in picked}
    print(f"選ばれた {len(picked)}銘柄 (高利回り {sum(v == '高利回り' for v in by.values())} / 優良 {sum(v == '優良' for v in by.values())})")
    for c in codes:
        st = stats.get(c)
        print(f"  {c}: " + ("取れず" if st is None else
              f"利回り{st['yield']:.2f}% 増配{st['increase_years']} 非減配{st['nocut_years']} → {by.get(c, '選ばれない')}"
              + (f" (高利回り枠の順位 {pool.index(c) + 1}位 / {len(pool)})" if c in pool else "")))


def main(codes):
    cfg = load_screening()
    today = date.today()
    try:
        meta = screen.universe_meta(screen.load_universe(cfg["markets"]))
    except Exception as e:
        print(f"JPX一覧が取れませんでした: {e}")
        meta = {}
    syms = [f"{c}.T" for c in codes]
    kw = dict(actions=True, group_by="ticker", auto_adjust=False, threads=True, progress=False)
    d11 = yf.download(syms, period="11y", **kw)
    dmax = yf.download(syms, period="max", **kw)
    for c, sym in zip(codes, syms):
        pick = lambda df: df[sym] if df is not None and sym in df.columns.get_level_values(0) else None
        report(c, pick(d11), pick(dmax), cfg, today, meta.get(c, {}))


if __name__ == "__main__":
    args = [c for c in sys.argv[1:] if c]
    if args and args[0] == "--batch":
        batch_check(args[1:], load_screening(), date.today())
    elif args and args[0] == "--full":
        full_check(args[1:], load_screening(), date.today())
    else:
        main(args or ["1835"])
