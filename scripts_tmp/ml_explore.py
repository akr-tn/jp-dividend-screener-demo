"""買い時の判定に使えるMLモデルの探索(使い捨て)。panel2(過去の各時点の指標・その後のリターン・減配)を使い、ウォークフォワードで比べる。

対象は、優良の候補(非減配10年以上・利回り2〜10%・売買代金5,000万円以上)。長期で持つ前提の、「買い時」を探す。
目的(何を当てるか)× 特徴量の組 × モデル を、同じ条件で比べる。試す組み合わせの数は、少なく、すべて表に出す(都合のよいものだけを選ばない)。
  目的 R1: 1年後の超過リターン(順位)   R3: 3年後の超過リターン(順位)   G3: 3年後に「減配なし かつ 配当込みで+15%以上」(良い結果)
  特徴量 all=全部 / timing=買い時の指標だけ(利回りの過去比・株価の位置・下落・変動) / state=銘柄の状態(利回り・非減配・増配・配当成長・変動・売買代金)
  モデル ridge / logit(線形)、hgb(浅い木の勾配ブースティング)、et(ExtraTrees。浅く、過学習しにくい設定)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor, HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score

from pipeline import backtest
from scripts_tmp.ml_check import rank_features

SETS = {
    "all": ["yield", "ypct", "ydev", "inc", "nocut", "g5", "dev200", "dd52", "pos52", "vol", "turnover"],
    "timing": ["ypct", "ydev", "dev200", "dd52", "pos52", "vol"],
    "state": ["yield", "nocut", "inc", "g5", "vol", "turnover"],
}
MIN_TRAIN = 4
GOOD_RET = 0.15     # G3: 3年間の配当込みリターンが、+15%以上(年およそ+5%)


def models(kind):
    if kind == "reg":
        return {"ridge": lambda: Ridge(alpha=50.0),
                "hgb": lambda: HistGradientBoostingRegressor(max_depth=2, learning_rate=0.05, max_iter=100, min_samples_leaf=150, random_state=0),
                "et": lambda: ExtraTreesRegressor(n_estimators=200, max_depth=4, min_samples_leaf=100, n_jobs=-1, random_state=0)}
    return {"logit": lambda: LogisticRegression(C=0.5, max_iter=500),
            "hgb": lambda: HistGradientBoostingClassifier(max_depth=2, learning_rate=0.05, max_iter=100, min_samples_leaf=150, random_state=0),
            "et": lambda: ExtraTreesClassifier(n_estimators=200, max_depth=4, min_samples_leaf=100, n_jobs=-1, random_state=0)}


def run(u, target_name, h, kind):
    """ウォークフォワード。(feature set, model) ごとに、時点ごとの指標を集計して返す。"""
    if kind == "reg":
        u = u.dropna(subset=[f"fwd{h}_ex"]).copy()
        u["_y"] = u.groupby("date")[f"fwd{h}_ex"].rank(pct=True)
        u["_e"] = u[f"fwd{h}_ex"]
    else:
        u = u.dropna(subset=["fwd3", "cut3"]).copy()
        u["_y"] = ((u["cut3"] == 0) & (u["fwd3"] >= GOOD_RET)).astype(int)
        u["_e"] = u["fwd3"] - u.groupby("date")["fwd3"].transform("mean")
    dates = sorted(u["date"].unique())
    rows = []
    for sname, cols in SETS.items():
        xr = rank_features(u, cols)
        for mname, mk in models(kind).items():
            pred = pd.Series(np.nan, index=u.index)
            for t in dates:
                t = pd.Timestamp(t)
                trd = [d for d in dates if pd.Timestamp(d) + pd.DateOffset(years=h) <= t]
                if len(trd) < MIN_TRAIN:
                    continue
                tr, te = u["date"].isin(trd), u["date"] == t
                if te.sum() < 30:
                    continue
                if kind == "cls" and (u.loc[tr, "_y"].nunique() < 2):
                    continue
                m = mk().fit(xr[tr], u.loc[tr, "_y"])
                pred[te] = m.predict_proba(xr[te])[:, 1] if kind == "cls" else m.predict(xr[te])
            tested = u[pred.notna()].assign(_p=pred[pred.notna()])
            ics, tops, aucs = [], [], []
            for _, g in tested.groupby("date"):
                if len(g) < 30:
                    continue
                ics.append(g["_p"].corr(g["_e"], method="spearman"))
                tops.append(g.loc[g["_p"].rank(pct=True) >= 0.8, "_e"].mean())
                if kind == "cls" and g["_y"].nunique() == 2:
                    aucs.append(roc_auc_score(g["_y"], g["_p"]))
            if ics:
                rows.append((sname, mname, len(ics), float(np.nanmean(ics)), float(np.nanmean(tops)), float(np.mean(aucs)) if aucs else float("nan")))
    return rows, (u["_y"].mean() if kind == "cls" else None)


def table(rows, kind):
    s = "| 特徴量 | モデル | 時点数 | 平均IC | 上位20%の超過リターン |" + (" 平均AUC |\n|---|---|--:|--:|--:|--:|\n" if kind == "cls" else "\n|---|---|--:|--:|--:|\n")
    for sname, mname, n, ic, top, auc in sorted(rows, key=lambda r: -(r[5] if kind == "cls" and not np.isnan(r[5]) else r[3])):
        s += f"| {sname} | {mname} | {n} | {ic:+.3f} | {top*100:+.1f}% |" + (f" {auc:.3f} |\n" if kind == "cls" else "\n")
    return s


def main(path, out=None):
    panel = pd.read_csv(path, parse_dates=["date"], dtype={"code": str})
    u = backtest.universe(panel)
    u = u[u["nocut"] >= 10].copy()
    md = ["# 買い時判定用のMLモデルの探索(優良の候補の中で)\n",
          f"対象: 非減配10年以上・利回り2〜10%・売買代金5,000万円以上。行 {len(u)}・銘柄 {u['code'].nunique()}・時点 {u['date'].nunique()}。超過リターン = 同じ時点の、優良の候補の平均との差。",
          "IC=予測の順位と、その後の超過リターンの順位の相関(0より大きいほど当たり)。時点は半年ごとで、リターンの期間は重なるので、時点数が少ない結果は、参考程度。\n"]
    for name, h, kind, title in (("R1", 1, "reg", "R1: 1年後の超過リターン"), ("R3", 3, "reg", "R3: 3年後の超過リターン"), ("G3", 3, "cls", f"G3: 3年後に、減配なし かつ 配当込みで+{int(GOOD_RET*100)}%以上")):
        rows, base = run(u, name, h, kind)
        md.append(f"## {title}" + (f"(良い結果の割合 {base*100:.0f}%)" if base is not None else "") + "\n")
        md.append(table(rows, kind) if rows else "学習できる時点が足りません\n")
    md.append("\n注意: 現在上場している銘柄だけが対象(生存者バイアス)。決算の指標(配当性向・利益・財務)は、過去の時点の値が無いため、入っていない。減配の判定には、特別配当の消滅による誤りがある。")
    text = "\n".join(md)
    print(text)
    if out:
        Path(out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
