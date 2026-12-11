"""決算の指標(PER・PBR・ROE・自己資本比率・利益成長・売上成長・営業利益率・配当性向・時価総額など)も入れたMLの探索(使い捨て)。

保存済みの生データ(Actionsのキャッシュ cache/raw.json.gz。取得はしない)から、過去の各時点の指標を復元する。
  - 株価・配当の指標(利回り・非減配・利回りの過去比・株価位置・変動)は、pipeline.backtest.stock_rows と同じ計算。
  - 決算の指標は、各時点で「決算期末の90日後までに分かっていた、直近の決算期」のものだけを使う(先読みしない)。
    yfinance で取れる決算は、直近4〜5期だけなので、決算の指標が使える時点は、2021年以降に限られる。
その後の結果: 1年後・3年後の超過リターン(同じ時点の平均との差)、1年内の減配(TTM配当が前の年より1割以上減る)。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score

from pipeline import backtest, config, rawcache
from scripts_tmp.ml_check2 import add_cut_flags
from scripts_tmp.ml_check import rank_features

LAG = pd.Timedelta(days=90)         # 決算期末から、決算が分かるまで(余裕を見て90日)
PRICE_F = ["yield", "ypct", "ydev", "inc", "nocut", "g5", "dev200", "dd52", "pos52", "vol"]
FUND_F = ["per", "pbr", "roe", "equity_ratio", "op_margin", "sales_g", "profit_g", "payout", "mcap", "de", "fcf_cover", "cash_ratio", "loss"]
LABEL = {"per": "PER", "pbr": "PBR", "roe": "ROE", "equity_ratio": "自己資本比率", "op_margin": "営業利益率", "sales_g": "売上成長", "profit_g": "利益成長",
         "payout": "配当性向", "mcap": "時価総額", "de": "負債/自己資本", "fcf_cover": "FCFの配当カバー", "cash_ratio": "現金/総資産", "loss": "赤字(1=赤字)",
         "yield": "利回り", "ypct": "利回りの過去比", "ydev": "利回りの偏差値", "inc": "連続増配", "nocut": "非減配年数", "g5": "配当の5年成長",
         "dev200": "200日線との差", "dd52": "高値からの下落", "pos52": "52週レンジの位置", "vol": "株価の変動"}
MIN_TRAIN = 2


def frame(raw):
    px = pd.Series({pd.Timestamp(d): p for d, p in raw["prices"]}).sort_index()
    dv = pd.Series({pd.Timestamp(d): v for d, v in raw["dividends"]}).sort_index()
    idx = px.index.union(dv.index)
    return pd.DataFrame({"Close": px.reindex(idx), "Dividends": dv.reindex(idx).fillna(0.0)})


def near(items, key, end, days=40):
    """決算期末が近い(±days)ものを選ぶ"""
    best = None
    for it in items:
        gap = abs((pd.Timestamp(it[key]) - pd.Timestamp(end)).days)
        if gap <= days and (best is None or gap < best[0]):
            best = (gap, it)
    return best[1] if best else None


def fund_at(raw, t, price, divs_ttm=None):
    """時点 t までに分かっていた、直近の決算期の指標"""
    fins = [f for f in raw.get("financials", []) if f.get("period_end") and pd.Timestamp(f["period_end"]) + LAG <= t]
    out = {k: np.nan for k in FUND_F}
    if not fins:
        return out
    fins.sort(key=lambda f: f["period_end"])
    f = fins[-1]
    prev = fins[-2] if len(fins) > 1 and 300 <= (pd.Timestamp(f["period_end"]) - pd.Timestamp(fins[-2]["period_end"])).days <= 430 else None
    b = near(raw.get("balance", []), "period_end", f["period_end"])
    c = near(raw.get("cashflow", []), "period_end", f["period_end"])
    ni, rev, op = f.get("net_income"), f.get("revenue"), f.get("op_income")
    sh = b.get("shares") if b else None
    eq, assets = (b.get("equity"), b.get("assets")) if b else (None, None)
    eps = f.get("eps") or (ni / sh if ni is not None and sh else None)
    if eps and eps > 0:
        out["per"] = price / eps
    if eq and eq > 0 and sh:
        out["pbr"] = price / (eq / sh)
        out["mcap"] = price * sh
        if ni is not None:
            out["roe"] = ni / eq * 100
        if b.get("liabilities") is not None:
            out["de"] = b["liabilities"] / eq * 100
    if eq and assets and assets > 0:
        out["equity_ratio"] = eq / assets * 100
        if b.get("cash") is not None:
            out["cash_ratio"] = b["cash"] / assets * 100
    if op is not None and rev:
        out["op_margin"] = op / rev * 100
    if prev:
        if rev and prev.get("revenue"):
            out["sales_g"] = (rev / prev["revenue"] - 1) * 100
        if ni is not None and prev.get("net_income") and prev["net_income"] > 0:
            out["profit_g"] = (ni / prev["net_income"] - 1) * 100
    if ni is not None:
        out["loss"] = float(ni < 0)
        if c and c.get("div_paid") is not None and ni > 0:
            out["payout"] = c["div_paid"] / ni * 100
    if c and c.get("div_paid"):
        fcf = (c.get("op_cf") or 0) + (c.get("capex") or 0) if c.get("op_cf") is not None else None
        if fcf is not None:
            out["fcf_cover"] = fcf / c["div_paid"]
    return out


def build_panel3(records):
    dates = [pd.Timestamp(y, m, d) for y in range(2019, 2026) for m, d in ((6, 30), (12, 31))]
    rows = []
    for r in records:
        raw = r["raw"]
        if not raw.get("prices") or not raw.get("dividends"):
            continue
        try:
            d = frame(raw)
            rs = backtest.stock_rows(raw["code"], d, dates, with_score=False)
            if not rs:
                continue
            rs = add_cut_flags(rs, d)
            close = d["Close"].dropna()
            for x in rs:
                price = float(close.asof(x["date"]))
                x.update(fund_at(raw, x["date"], price))
                x["turnover"] = raw.get("avg_turnover") or np.nan     # 売買代金は、取得時点の値で代用(流動性の足切りだけに使う)
                x["sector"] = raw.get("sector")
            rows += rs
        except Exception as e:
            print(f"  skip {raw.get('code')}: {e}")
    return pd.DataFrame(rows)


def univariate(u, label):
    s = f"### {label}(行 {len(u)}・銘柄 {u['code'].nunique()}・時点 {u['date'].nunique()})\nIC=指標の順位と、その後の超過リターンの順位の相関(+ なら、指標が大きいほど、その後が良かった)。AUC=指標が大きいほど、1年内に減配しやすかったか(0.5=関係なし、>0.5=大きいほど減配しやすい)。\n\n| 指標 | 欠損率 | 1年後IC | 3年後IC | 1年内の減配AUC |\n|---|--:|--:|--:|--:|\n"
    res = []
    for c in PRICE_F + FUND_F:
        miss = u[c].isna().mean()
        cells = []
        for h in (1, 3):
            t = f"fwd{h}"
            ex = u[t] - u.groupby("date")[t].transform("mean")
            ics = []
            for _, g in u.assign(_e=ex).dropna(subset=[c, "_e"]).groupby("date"):
                if len(g) >= 30 and g[c].nunique() > 2:
                    ics.append(g[c].corr(g["_e"], method="spearman"))
            cells.append((float(np.nanmean(ics)), len(ics)) if ics else (np.nan, 0))
        aucs = []
        for _, g in u.dropna(subset=[c, "cut1"]).groupby("date"):
            if g["cut1"].nunique() == 2 and g[c].nunique() > 2:
                aucs.append(roc_auc_score(g["cut1"], g[c]))
        res.append((c, miss, cells[0], cells[1], float(np.mean(aucs)) if aucs else np.nan))
    for c, miss, c1, c3, auc in sorted(res, key=lambda r: -abs(r[2][0]) if not np.isnan(r[2][0]) else 0):
        f = lambda v: "-" if np.isnan(v[0]) else f"{v[0]:+.3f}(n={v[1]})"
        s += f"| {LABEL[c]}({c}) | {miss*100:.0f}% | {f(c1)} | {f(c3)} | {'-' if np.isnan(auc) else f'{auc:.3f}'} |\n"
    return s


def walk(u, feats, target):
    """ウォークフォワード。target: ret1(1年後の超過リターンの順位) / cut1(1年内の減配)"""
    u = u.dropna(subset=["fwd1_ex"] if target == "ret1" else ["cut1"]).copy()
    xr = rank_features(u, feats)
    y = u.groupby("date")["fwd1_ex"].rank(pct=True) if target == "ret1" else u["cut1"].astype(int)
    dates = sorted(u["date"].unique())
    out = {}
    for name, mk in ((("ridge", lambda: Ridge(alpha=50.0)), ("hgb", lambda: HistGradientBoostingRegressor(max_depth=2, learning_rate=0.05, max_iter=80, min_samples_leaf=100, random_state=0)))
                     if target == "ret1" else (("logit", lambda: LogisticRegression(C=0.5, max_iter=500)), ("hgb", lambda: HistGradientBoostingClassifier(max_depth=2, learning_rate=0.05, max_iter=80, min_samples_leaf=100, random_state=0)))):
        pred = pd.Series(np.nan, index=u.index)
        for t in dates:
            t = pd.Timestamp(t)
            trd = [d for d in dates if pd.Timestamp(d) + pd.DateOffset(years=1) <= t]
            if len(trd) < MIN_TRAIN:
                continue
            tr, te = u["date"].isin(trd), u["date"] == t
            if te.sum() < 30 or (target == "cut1" and y[tr].nunique() < 2):
                continue
            m = mk().fit(xr[tr], y[tr])
            pred[te] = m.predict_proba(xr[te])[:, 1] if target == "cut1" else m.predict(xr[te])
        tested = u[pred.notna()].assign(_p=pred[pred.notna()])
        vals = []
        for _, g in tested.groupby("date"):
            if target == "ret1":
                vals.append((g["_p"].corr(g["fwd1_ex"], method="spearman"), g.loc[g["_p"].rank(pct=True) >= 0.8, "fwd1_ex"].mean()))
            elif g["cut1"].nunique() == 2:
                vals.append((roc_auc_score(g["cut1"], g["_p"]), g.loc[g["_p"].rank(pct=True) >= 0.8, "cut1"].mean()))
        if vals:
            out[name] = (len(vals), float(np.nanmean([v[0] for v in vals])), float(np.nanmean([v[1] for v in vals])), len(tested))
    return out


def ml_table(u):
    s = ""
    for target, title, m1, m2 in (("ret1", "1年後の超過リターン(順位)を当てる", "平均IC", "上位20%の超過リターン"), ("cut1", "1年内の減配を当てる", "平均AUC", "リスク上位20%の減配率")):
        s += f"\n### {title}\n\n| 特徴量 | モデル | 検証時点数 | {m1} | {m2} | 検証行数 |\n|---|---|--:|--:|--:|--:|\n"
        for fname, feats in (("株価・配当だけ", PRICE_F), ("決算の指標だけ", FUND_F), ("全部", PRICE_F + FUND_F)):
            for mname, (n, a, b, rows) in walk(u, feats, target).items():
                s += f"| {fname} | {mname} | {n} | {a:+.3f} | {b*100:+.1f}% | {rows} |\n"
    return s


def main(out=None):
    cache = rawcache.load(config.RAW_PATH, max_age_days=10_000)
    if not cache:
        raise SystemExit("保存済みの生データがありません")
    print(f"生データ: {len(cache['records'])}銘柄(取得日 {cache['fetched_on']})")
    p = build_panel3(cache["records"])
    u = backtest.universe(p)
    u = u[u["date"] >= pd.Timestamp(2021, 6, 30)]          # 決算の指標が使える時点(4〜5期の決算が取れる範囲)
    has = u[FUND_F].notna().any(axis=1)
    md = ["# 決算の指標も入れたMLの探索\n",
          f"生データ {len(cache['records'])}銘柄(取得日 {cache['fetched_on']})。検証の対象: 利回り2〜10%、2021年6月以降の時点。行 {len(u)}・銘柄 {u['code'].nunique()}・時点 {u['date'].nunique()}。決算の指標が1つでもある行: {has.mean()*100:.0f}%。",
          "対象の銘柄は、このアプリの自動選定(いまの条件で選んだ銘柄)とウォッチ銘柄です。選び方の偏りと生存者バイアスがあります。時点が少ない(決算が4〜5期しか取れない)ので、結果は、傾向を見る程度です。\n",
          "## 1. 指標ごとの、その後との関係(学習なし)\n", univariate(u, "全体(利回り2〜10%)"), "\n", univariate(u[u["nocut"] >= 10], "優良の候補(非減配10年以上)"),
          "\n## 2. MLのウォークフォワード(探索。検証できる時点が少ない)\n", ml_table(u[has]),
          "\n注意: 減配の判定には、特別配当の消滅による誤りがある。決算の指標は、yfinance の年次の値から復元した概算(金融業などは欠損が多い)。"]
    text = "\n".join(md)
    print(text)
    if out:
        Path(out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
