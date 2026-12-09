"""保存済みの生データから、指定した銘柄の中身と判定を表示する(調査用。ネットワークには接続しない)。

    python -m pipeline.show 9433 8058

利回り・株価が正しいか、優良銘柄の判定の根拠(非減配・連続増配・警告)を確かめるときに使う。
"""
import sys
from collections import Counter
from datetime import date

from . import rawcache
from .config import RAW_PATH, load_screening, quality_criteria
from .metrics import annual_dividends, best_streaks, build, streaks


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


# 一般に「優良な高配当・増配銘柄」として挙げられることの多い銘柄の例(筆者の知識による目安。最新の実績とは限らない)
REFERENCE = {
    "9433": "KDDI", "9432": "NTT", "9434": "ソフトバンク", "8058": "三菱商事", "8001": "伊藤忠商事", "8031": "三井物産",
    "2914": "JT", "4452": "花王", "8593": "三菱HCキャピタル", "7466": "SPK", "4732": "ユー・エス・エス", "8316": "三井住友FG",
    "8306": "三菱UFJ", "8766": "東京海上HD", "1928": "積水ハウス", "1925": "大和ハウス工業", "7751": "キヤノン",
    "5108": "ブリヂストン", "4063": "信越化学工業", "8591": "オリックス", "9984": "ソフトバンクG", "6501": "日立製作所",
}


def _pct(vals, ps=(10, 25, 50, 75, 90)):
    v = sorted(x for x in vals if x is not None)
    if not v:
        return "データなし"
    return " ".join(f"p{p}={v[min(len(v) - 1, int(len(v) * p / 100))]:.3g}" for p in ps) + f"  (n={len(v)})"


def legacy_diff(rows, qcfg):
    """旧基準(暦年で集計・配当性向とROEの条件なし)との差: 新しく優良になった銘柄と、優良でなくなった銘柄。"""
    c = quality_criteria(qcfg)
    today = date.fromisoformat(max(s["metrics"]["price_date"] for _, s in rows if s["metrics"]["price_date"]))
    added, removed = [], []
    for rec, s in rows:
        m = s["metrics"]
        inc, noc = streaks(annual_dividends(rec["raw"]["dividends"], today))     # 旧: 暦年
        old = noc >= c["min_nocut_years"] and inc >= c["min_increase_years"] and not s["signal"]["warnings"]
        if s["quality"] and not old:
            added.append(f"{rec['raw']['code']} {str(s['name'])[:10]}(決算{m['fy_month']}月 増配{m['increase_years']}/非減配{m['nocut_years']}、旧は{inc}/{noc})")
        if old and not s["quality"]:
            why = []
            if m["increase_years"] < c["min_increase_years"] or m["nocut_years"] < c["min_nocut_years"]:
                why.append(f"決算期で数えると増配{m['increase_years']}/非減配{m['nocut_years']}")
            if m["payout"] is not None and m["payout"] > c["max_payout"]:
                why.append(f"配当性向{m['payout']}%")
            if m["roe"] is not None and m["roe"] < c["min_roe"]:
                why.append(f"ROE{m['roe']}%")
            if m["market_cap"] is not None and m["market_cap"] < c["min_market_cap_oku"] * 1e8:
                why.append(f"時価総額{m['market_cap'] / 1e8:.0f}億円")
            if rec["raw"].get("avg_turnover") is not None and rec["raw"]["avg_turnover"] < c["min_turnover_man"] * 1e4:
                why.append(f"売買代金{rec['raw']['avg_turnover'] / 1e6:.0f}百万円")
            removed.append(f"{rec['raw']['code']} {str(s['name'])[:10]}({', '.join(why)})")
    print(f"\n--- 旧基準との差 ---\n新しく優良: {len(added)}銘柄")
    for a in added:
        print("  +", a)
    print(f"優良でなくなった: {len(removed)}銘柄")
    for r in removed:
        print("  -", r)
    print("決算月の分布(全銘柄):", dict(sorted(Counter(s["metrics"]["fy_month"] for _, s in rows).items())))


def distributions(rows, q):
    """E(流動性)・F(配当のキャッシュ裏付け)の条件を決めるための分布。優良の銘柄と、全体を並べる。"""
    def col(rs, f):
        return [f(s["metrics"]) for _, s in rs]
    for label, rs in (("優良", q), ("全体", rows)):
        print(f"\n--- 分布: {label} {len(rs)}銘柄 ---")
        to = col(rs, lambda m: m["avg_turnover"])
        print("1日の平均売買代金(円):", _pct(to))
        print("  売買代金 <1千万:", sum(1 for x in to if x is not None and x < 1e7), " <5千万:", sum(1 for x in to if x is not None and x < 5e7),
              " <1億:", sum(1 for x in to if x is not None and x < 1e8), " <5億:", sum(1 for x in to if x is not None and x < 5e8), " 不明:", sum(1 for x in to if x is None))
        mc = col(rs, lambda m: m["market_cap"])
        print("時価総額(億円):", _pct([x / 1e8 for x in mc if x]))
        print("  時価総額 <100億:", sum(1 for x in mc if x and x < 1e10), " <300億:", sum(1 for x in mc if x and x < 3e10),
              " <1000億:", sum(1 for x in mc if x and x < 1e11), " 不明:", sum(1 for x in mc if not x))
        fc = col(rs, lambda m: m["fcf_coverage"])
        print("FCFの配当カバー率(倍):", _pct(fc))
        print("  カバー率 <0.5:", sum(1 for x in fc if x is not None and x < 0.5), " <1.0:", sum(1 for x in fc if x is not None and x < 1.0),
              " <1.5:", sum(1 for x in fc if x is not None and x < 1.5), " 不明:", sum(1 for x in fc if x is None))
    low = [(rec, s) for rec, s in q if (s["metrics"]["avg_turnover"] or 0) < 1e8 or (s["metrics"]["fcf_coverage"] is not None and s["metrics"]["fcf_coverage"] < 1.0)]
    print(f"\n--- 優良のうち、売買代金1億円未満、またはFCFカバー率1倍未満: {len(low)}銘柄 ---")
    for rec, s in sorted(low, key=lambda x: (x[1]["metrics"]["avg_turnover"] or 0)):
        m = s["metrics"]
        print(f"{rec['raw']['code']} {str(s['name'])[:12]:<12} 売買代金{(m['avg_turnover'] or 0) / 1e6:>7.0f}百万 時価総額{(m['market_cap'] or 0) / 1e8:>6.0f}億 FCFカバー{m['fcf_coverage'] if m['fcf_coverage'] is not None else '-'} 規模{s.get('size') or '-'}")


def streak_stats(cache, qcfg):
    """連続増配・非減配の年数の分布と、配当の履歴の長さ。『同じ年数が多い』ときの原因(履歴の長さで頭打ちになっていないか)を調べる。"""
    rows = []
    for rec in cache["records"]:
        s = build(rec["raw"], cache["fetched_on"], quality=qcfg)
        m = s["metrics"]
        divs = rec["raw"]["dividends"]
        rows.append({"code": rec["raw"]["code"], "name": str(s["name"]), "inc": m["increase_years"], "noc": m["nocut_years"],
                     "years": m["annual_years"], "first": divs[0][0][:4] if divs else None, "fy": m["fy_month"]})
    h = lambda key: dict(sorted(Counter(r[key] for r in rows).items(), key=lambda kv: (kv[0] is None, kv[0])))
    print(f"\n全 {len(rows)} 銘柄")
    print("非減配の年数 分布:", h("noc"))
    print("連続増配の年数 分布:", h("inc"))
    print("集計できた決算期の数(=履歴の長さ) 分布:", h("years"))
    print("最初の配当の年 分布:", h("first"))
    capped = [r for r in rows if r["years"] > 1 and r["noc"] >= r["years"] - 1]
    print(f"\n非減配が『履歴の長さで頭打ち』(非減配 = 決算期の数 - 1): {len(capped)}銘柄(うち減配なしで履歴の最初まで届いた銘柄)")
    print("  頭打ちの年数 分布:", dict(sorted(Counter(r["noc"] for r in capped).items())))
    for n in (12,):
        sel = [r for r in rows if r["noc"] == n]
        cap = [r for r in sel if r in capped]
        print(f"\n非減配={n}年: {len(sel)}銘柄(頭打ち {len(cap)}銘柄)。最初の配当の年:", dict(sorted(Counter(r["first"] for r in sel).items())))
        print("  決算月:", dict(sorted(Counter(r["fy"] for r in sel).items())))
        print("  例:", [(r["code"], r["name"][:8], f"増配{r['inc']}", f"履歴{r['years']}期", r["first"]) for r in sel[:12]])


def summary(cache, qcfg):
    """優良判定の全体像: 優良に入った銘柄、惜しい銘柄(非減配は十分だが連続増配が足りない)、基準の例との照合。"""
    rows = []
    for rec in cache["records"]:
        s = build(rec["raw"], cache["fetched_on"], quality=qcfg)
        rows.append((rec, s))
    q = [(r, s) for r, s in rows if s["quality"]]
    c = quality_criteria(qcfg)
    print(f"\n全 {len(rows)} 銘柄(うちウォッチ {sum(1 for r, _ in rows if r['tk'].get('watch'))})")
    print(f"優良 {len(q)} 銘柄(ウォッチ {sum(1 for r, _ in q if r['tk'].get('watch'))} / 自動選定 {sum(1 for r, _ in q if not r['tk'].get('watch'))})"
          f"  基準: 非減配{c['min_nocut_years']}年以上・連続増配{c['min_increase_years']}年以上・配当性向{c['max_payout']}%以下・ROE{c['min_roe']}%以上"
          f"・時価総額{c['min_market_cap_oku']:.0f}億円以上・売買代金{c['min_turnover_man']:.0f}万円以上・警告なし")

    def line(rec, s):
        m, sg = s["metrics"], s["signal"]
        return (f"{rec['raw']['code']} {str(s['name'])[:14]:<14} 増配{m['increase_years']:>2} 非減配{m['nocut_years']:>2} "
                f"利回り{m['yield'] if m['yield'] is not None else '-':>5} 性向{m['payout'] if m['payout'] is not None else '-':>5} "
                f"ROE{m['roe'] if m['roe'] is not None else '-':>5} 規模{s.get('size') or '-'} {s.get('style') or '-'} "
                f"{s.get('sector') or '-'} score{sg['score']} {sg['label']}")

    print("\n--- 優良(連続増配の長い順) ---")
    for rec, s in sorted(q, key=lambda x: -x[1]["metrics"]["increase_years"]):
        print(line(rec, s))
    near = [(r, s) for r, s in rows if not s["quality"] and s["metrics"]["nocut_years"] >= c["min_nocut_years"]
            and not s["signal"]["warnings"]]
    print(f"\n--- 非減配{c['min_nocut_years']}年以上・警告なしなのに優良でない銘柄(連続増配が{c['min_increase_years']}年未満) {len(near)}銘柄 ---")
    for rec, s in sorted(near, key=lambda x: -x[1]["metrics"]["nocut_years"])[:40]:
        print(line(rec, s))
    legacy_diff(rows, qcfg)
    distributions(rows, q)
    print("\n--- 基準の例との照合 ---")
    by = {r["raw"]["code"]: (r, s) for r, s in rows}
    for code, name in REFERENCE.items():
        if code not in by:
            print(f"{code} {name}: 対象外(取得していない)")
            continue
        rec, s = by[code]
        why = "優良" if s["quality"] else "×(" + "; ".join(s["signal"]["warnings"] or [f"連続増配{s['metrics']['increase_years']}年・非減配{s['metrics']['nocut_years']}年"]) + ")"
        print(f"{code} {name}: {why}  | {line(rec, s)[7:]}")


def main(codes):
    cache = rawcache.load(RAW_PATH, today=date.today(), max_age_days=3650)
    if not cache:
        sys.exit("保存済みの生データがありません")
    print(f"生データ: 取得日 {cache['fetched_on']} / {len(cache['records'])}銘柄 / 失敗 {cache['failed']}")
    qcfg = load_screening().get("quality")
    special = {"quality": summary, "streaks": streak_stats}
    for kw in [c for c in codes if c in special]:
        special[kw](cache, qcfg)
    codes = [c for c in codes if c not in special]
    if not codes:
        return
    by = {r["tk"]["code"]: r for r in cache["records"]}
    for code in codes:
        if code in by:
            show(by[code], cache["fetched_on"], qcfg)
        else:
            print(f"\n{code}: 生データにありません(取得対象外、または取得に失敗)")


if __name__ == "__main__":
    main(sys.argv[1:])
