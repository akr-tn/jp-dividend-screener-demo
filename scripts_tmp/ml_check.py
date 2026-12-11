"""機械学習は、いまの手作りの点数より当たるか(使い捨ての検証。リポジトリには入れない)。

入力: pipeline.backtest が作った panel.csv.gz(過去の各時点の指標と、その後1年・3年の配当込みリターン)。
やること: ウォークフォワード(過去だけで学習 → その後の時点を予測)で、各時点の「予測の順位」と「その後の超過リターンの順位」の相関(IC)を比べる。
  - 学習に使う時点は、「予測する時点より、リターンが確定している(期間が終わっている)もの」だけ。先読みしない。
  - 比べる相手: 手作りの簡易スコア、利回り、利回りの過去比 など(1つの指標だけで並べた場合)
"""
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from pipeline import backtest

FEATURES = ["yield", "ypct", "ydev", "inc", "nocut", "g5", "dev200", "dd52", "pos52", "vol", "turnover"]
MIN_TRAIN_DATES = 5     # 学習に使う時点の数の最小(半年ごと)
SEED = 0


def rank_features(u, cols):
    """各時点の中での順位(0〜1)にそろえる(時期による水準の違いを消す)。欠損は、真ん中(0.5)"""
    r = u.groupby("date")[cols].rank(pct=True)
    return r.fillna(0.5)


def ic(pred, target):
    return pd.Series(pred).corr(pd.Series(target), method="spearman")


def eval_scores(frame, name_to_pred, target, rows):
    """時点ごとのIC・上位20%/下位20%の、その後の超過リターンを集計する"""
    out = []
    for name, pred in name_to_pred.items():
        d = frame.assign(_p=pred)
        ics, tops, bots = [], [], []
        for _, g in d.groupby("date"):
            g = g.dropna(subset=["_p", target])
            if len(g) < 50:
                continue
            ics.append(ic(g["_p"].values, g[target].values))
            q = g["_p"].rank(pct=True)
            tops.append(g.loc[q >= 0.8, target].mean())
            bots.append(g.loc[q <= 0.2, target].mean())
        if not ics:
            continue
        n = len(ics)
        m = float(np.nanmean(ics))
        se = float(np.nanstd(ics, ddof=1) / np.sqrt(n)) if n > 1 else float("nan")
        out.append((name, n, m, m / se if se else float("nan"), float(np.mean([x > 0 for x in ics])), float(np.nanmean(tops)), float(np.nanmean(bots))))
    return out


def walk_forward(u, h):
    target = f"fwd{h}_ex"
    u = u.dropna(subset=[target]).copy()
    xr = rank_features(u, FEATURES)
    y = u.groupby("date")[target].rank(pct=True)          # 目的は、順位(外れ値に引きずられない)
    dates = sorted(u["date"].unique())
    preds = {k: pd.Series(np.nan, index=u.index) for k in ("ridge", "hgb")}
    last_coef = None
    for t in dates:
        t = pd.Timestamp(t)
        train_dates = [d for d in dates if pd.Timestamp(d) + pd.DateOffset(years=h) <= t]   # リターンが確定している時点だけ
        if len(train_dates) < MIN_TRAIN_DATES:
            continue
        tr, te = u["date"].isin(train_dates), u["date"] == t
        if te.sum() < 50:
            continue
        r = Ridge(alpha=50.0).fit(xr[tr], y[tr])
        preds["ridge"][te] = r.predict(xr[te])
        last_coef = dict(zip(FEATURES, r.coef_))
        g = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=200, random_state=SEED).fit(xr[tr], y[tr])
        preds["hgb"][te] = g.predict(xr[te])
    tested = u[preds["ridge"].notna()]
    base = {}
    for c, sign in (("score", 1), ("yield", 1), ("ypct", 1), ("ydev", 1), ("nocut", 1), ("inc", 1), ("dd52", -1), ("pos52", -1), ("vol", -1)):
        if c in u:
            base["【単独】" + c] = sign * u.loc[tested.index, c]
    allp = {**{"【ML】" + k: v.loc[tested.index] for k, v in preds.items()}, **base}
    return tested, allp, target, last_coef, len(dates)


def fmt(rows):
    s = "| 並べ方 | 時点数 | 平均IC | t値(目安) | IC>0の割合 | 上位20%の超過 | 下位20%の超過 |\n|---|--:|--:|--:|--:|--:|--:|\n"
    for name, n, m, t, pos, top, bot in rows:
        s += f"| {name} | {n} | {m:+.3f} | {t:+.1f} | {pos*100:.0f}% | {top*100:+.1f}% | {bot*100:+.1f}% |\n"
    return s


def main(path):
    panel = pd.read_csv(path, parse_dates=["date"])
    u = backtest.universe(panel)
    print(f"panel {len(panel)} 行 / 検証の対象 {len(u)} 行 / 銘柄 {u['code'].nunique()} / 時点 {u['date'].nunique()} ({u['date'].min():%Y-%m} 〜 {u['date'].max():%Y-%m})")
    md = ["# 機械学習は、手作りの点数より当たるか(ウォークフォワード)\n",
          f"対象: 利回り2〜10%・売買代金5,000万円以上。行 {len(u)}・銘柄 {u['code'].nunique()}・時点 {u['date'].nunique()}。",
          "IC = 予測(並べ方)の順位と、その後の超過リターン(同じ時点の平均との差)の順位の相関。0より大きいほど、当たっている。t値は、時点が半年ごとで、リターンの期間が重なるため、甘めに出る(目安)。\n"]
    for h in (1, 3):
        if f"fwd{h}_ex" not in u:
            continue
        tested, allp, target, coef, nd = walk_forward(u, h)
        if tested.empty:
            md.append(f"## {h}年後: 学習できる時点が足りません\n")
            continue
        rows = eval_scores(tested, allp, target, None)
        md.append(f"## {h}年後の超過リターン(検証 {tested['date'].nunique()}時点: {tested['date'].min():%Y-%m} 〜 {tested['date'].max():%Y-%m}、{len(tested)}行)\n")
        md.append(fmt(sorted(rows, key=lambda r: -r[2])))
        if coef:
            md.append("\nリッジ回帰の係数(最後の学習。順位にそろえた指標。プラス=大きいほど、その後が良かった)\n")
            md.append(" / ".join(f"{k} {v:+.3f}" for k, v in sorted(coef.items(), key=lambda kv: -abs(kv[1]))) + "\n")
    md.append("\n注意: 現在上場している銘柄だけが対象(生存者バイアス)。決算の指標(ROE・PERなど)は、過去の時点の値が無いため、入っていない。")
    text = "\n".join(md)
    print(text)
    out = sys.argv[2] if len(sys.argv) > 2 else None
    if out:
        open(out, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    main(sys.argv[1])
