"""目的に合わせた検証(使い捨て): 「長期で持てる(減配しない)」と「買い時」を、別々に調べる。

A. 減配の予測: 過去の時点で、その後1年・3年のうちに、配当が1割以上減ったか。何で当たるか(非減配年数・利回り・株価の下落・MLなど)。
B. 優良な銘柄(非減配10年以上)の中だけで、買い時の指標(利回りの過去比・株価の下落など)は、その後のリターンと関係したか。
C. グループごとの、減配率とその後のリターン(高利回りは罠か、非減配の実績は効くか)。
panel2 は、pipeline.backtest の panel に、その後の減配の有無(cut1・cut3)を足したもの。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from pipeline import backtest, config, screen
from scripts_tmp.ml_check import FEATURES, rank_features

CUT = 0.10      # 直近1年の配当(TTM)が、前の年より1割以上減ったら、減配とする
SEED = 0


def add_cut_flags(rows, d):
    """各時点 t の行に、その後の減配の有無を足す。k年後のTTM配当が、(k-1)年後のTTMより1割以上減っていれば、減配。"""
    d = backtest._naive(d)
    div = d["Dividends"].fillna(0)
    div = div[div > 0]
    last = d["Close"].dropna().index[-1]

    def ttm(x):
        return float(div[(div.index > x - pd.Timedelta(days=365)) & (div.index <= x)].sum())
    for r in rows:
        t = r["date"]
        flags, ok = [], True
        for k in range(3):
            a, b = t + pd.DateOffset(years=k), t + pd.DateOffset(years=k + 1)
            if last < b - pd.Timedelta(days=10):
                ok = False
                break
            s0, s1 = ttm(a), ttm(b)
            flags.append(bool(s0 > 0 and s1 < (1 - CUT) * s0))
        n = len(flags)
        r["cut1"] = float(flags[0]) if n >= 1 else np.nan
        r["cut3"] = float(any(flags)) if ok and n == 3 else np.nan
    return rows


def build_panel2(path):
    orig = backtest.stock_rows

    def wrapped(code, d, dates, with_score=True):
        rows = orig(code, d, dates, with_score)
        return add_cut_flags(rows, d) if rows else rows
    backtest.stock_rows = wrapped
    cfg = config.SCREENING_PATH.read_text(encoding="utf-8")
    import json
    uni = screen.load_universe(json.loads(cfg)["markets"])
    codes = [c for c, *_ in uni]
    dates = backtest.rebalance_dates(backtest.DATA_START, pd.Timestamp.today().normalize())
    panel, got = backtest.fetch_and_build(codes, dates, with_score=False)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(path, index=False)
    print(f"panel2 {len(panel)} 行 / 銘柄 {got}")


def pct(x):
    return "-" if pd.isna(x) else f"{x*100:.1f}%"


def groups_table(u):
    G = [("全体(利回り2〜10%)", lambda x: x["yield"] > 0),
         ("非減配10年以上(優良の候補)", lambda x: x["nocut"] >= 10),
         ("非減配10年以上・利回り3〜5%", lambda x: (x["nocut"] >= 10) & x["yield"].between(3, 5)),
         ("非減配10年以上・利回り6%以上", lambda x: (x["nocut"] >= 10) & (x["yield"] >= 6)),
         ("非減配5年未満", lambda x: x["nocut"] < 5),
         ("利回り6%以上(非減配の条件なし)", lambda x: x["yield"] >= 6),
         ("非減配10年以上・株価が高値から3割以上下落", lambda x: (x["nocut"] >= 10) & (x["dd52"] <= -0.3)),
         ("非減配10年以上・連続増配3年以上", lambda x: (x["nocut"] >= 10) & (x["inc"] >= 3))]
    s = "| グループ | 行数 | 1年内に減配 | 3年内に減配 | 1年後の超過リターン | 3年後の超過リターン |\n|---|--:|--:|--:|--:|--:|\n"
    for name, f in G:
        g = u[f(u)]
        s += f"| {name} | {len(g)} | {pct(g['cut1'].mean())} | {pct(g['cut3'].mean())} | {pct(g['fwd1_ex'].mean())} | {pct(g['fwd3_ex'].mean())} |\n"
    return s


def cut_models(u, sub, label, h):
    target = f"cut{h}"
    u = u[sub(u)].dropna(subset=[target]).copy()
    xr = rank_features(u, FEATURES)
    dates = sorted(u["date"].unique())
    preds = {k: pd.Series(np.nan, index=u.index) for k in ("logit", "hgb")}
    for t in dates:
        t = pd.Timestamp(t)
        tr_dates = [d for d in dates if pd.Timestamp(d) + pd.DateOffset(years=h) <= t]
        if len(tr_dates) < 4:
            continue
        tr, te = u["date"].isin(tr_dates), u["date"] == t
        if te.sum() < 50 or u.loc[tr, target].sum() < 20 or u.loc[te, target].nunique() < 2:
            continue
        preds["logit"][te] = LogisticRegression(C=0.5, max_iter=500).fit(xr[tr], u.loc[tr, target]).predict_proba(xr[te])[:, 1]
        preds["hgb"][te] = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=100, random_state=SEED).fit(xr[tr], u.loc[tr, target]).predict_proba(xr[te])[:, 1]
    tested = u[preds["logit"].notna()]
    if tested.empty:
        return f"### {label}・{h}年内の減配: 学習できる時点が足りません\n"
    cand = {"【ML】logit": preds["logit"], "【ML】hgb": preds["hgb"]}
    for c, sign in (("nocut", -1), ("inc", -1), ("g5", -1), ("yield", 1), ("ypct", 1), ("dd52", -1), ("vol", 1), ("dev200", -1)):   # 符号は、「大きいほど、減配しやすい」向きにそろえる
        cand["【単独】" + c + ("(小さいほどリスク)" if sign == -1 else "(大きいほどリスク)")] = sign * u[c]
    rows = []
    for name, p in cand.items():
        p = p.loc[tested.index]
        aucs, tops = [], []
        for _, g in tested.assign(_p=p).groupby("date"):
            g = g.dropna(subset=["_p"])
            if g[target].nunique() < 2:
                continue
            aucs.append(roc_auc_score(g[target], g["_p"]))
            tops.append(g.loc[g["_p"].rank(pct=True) >= 0.8, target].mean())
        if aucs:
            rows.append((name, len(aucs), float(np.mean(aucs)), float(np.mean(tops))))
    base = tested[target].mean()
    s = f"### {label}・{h}年内の減配(検証 {tested['date'].nunique()}時点、{len(tested)}行、全体の減配率 {pct(base)})\nAUC: 0.5=当てずっぽう、1.0=完全。「上位20%」=リスクが高いと予測した20%の、実際の減配率。\n\n| 並べ方 | 時点数 | 平均AUC | 上位20%の減配率 |\n|---|--:|--:|--:|\n"
    for name, n, a, t in sorted(rows, key=lambda r: -r[2]):
        s += f"| {name} | {n} | {a:.3f} | {pct(t)} |\n"
    return s


def timing_in_quality(u):
    q = u[u["nocut"] >= 10].copy()
    s = f"### 優良(非減配10年以上)の中での、買い時の指標(行 {len(q)}・銘柄 {q['code'].nunique()}・時点 {q['date'].nunique()})\nIC=指標の順位と、その後の超過リターン(優良の中の平均との差)の順位の相関。\n\n| 指標(向き) | 1年後IC | 上位20%の超過 | 3年後IC | 上位20%の超過 |\n|---|--:|--:|--:|--:|\n"
    for c, sign, nm in (("yield", 1, "利回りが高い"), ("ypct", 1, "利回りが自分の過去より高い"), ("ydev", 1, "利回りの偏差値が高い"), ("dd52", -1, "高値から下がっている"), ("pos52", -1, "52週レンジの下のほう"), ("dev200", -1, "200日線より下"), ("vol", -1, "値動きが小さい"), ("g5", 1, "配当の5年成長が高い")):
        cells = []
        for h in (1, 3):
            t = f"fwd{h}"
            ex = q[t] - q.groupby("date")[t].transform("mean")
            ics, tops = [], []
            for _, g in q.assign(_x=sign * q[c], _e=ex).dropna(subset=["_x", "_e"]).groupby("date"):
                if len(g) < 30:
                    continue
                ics.append(g["_x"].corr(g["_e"], method="spearman"))
                tops.append(g.loc[g["_x"].rank(pct=True) >= 0.8, "_e"].mean())
            cells += [f"{np.nanmean(ics):+.3f}" if ics else "-", pct(np.nanmean(tops)) if tops else "-"]
        s += f"| {nm}({c}) | " + " | ".join(cells) + " |\n"
    return s


def main(path, out=None):
    if not Path(path).exists():
        build_panel2(path)
    panel = pd.read_csv(path, parse_dates=["date"], dtype={"code": str})
    u = backtest.universe(panel)
    md = ["# 目的に合わせた検証(長期で持てる・買い時)\n",
          f"対象: 利回り2〜10%・売買代金5,000万円以上。行 {len(u)}・銘柄 {u['code'].nunique()}・時点 {u['date'].nunique()}。減配 = その後のTTM配当が、前の年より1割以上減ること(特別配当の消滅も含むので、実際より多めに出る)。\n",
          "## C. グループごとの減配率とリターン\n", groups_table(u), "\n## A. 減配は、予測できたか\n"]
    for sub, label in ((lambda x: x["nocut"] >= 5, "非減配5年以上"), (lambda x: x["nocut"] >= 10, "非減配10年以上")):
        for h in (3, 1):
            md.append(cut_models(u, sub, label, h))
    md += ["\n## B. 優良の中での、買い時\n", timing_in_quality(u),
           "\n注意: 現在上場している銘柄だけが対象(生存者バイアス: 減配が少なく、リターンが良く出る)。配当性向・利益・財務・キャッシュフローなど、減配の理由になる決算の指標は、過去の時点の値が無いため、入っていない。"]
    text = "\n".join(md)
    print(text)
    if out:
        Path(out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
