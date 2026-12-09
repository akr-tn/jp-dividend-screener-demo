"""検証(バックテスト): 各指標・ルールが、その後の1年・3年のリターンと関係していたかを調べる。

無料の yfinance の一括取得(株価・配当の長い履歴)だけで、次を行う。
1. 過去の各時点(半年ごと)に、その時点で分かっていたデータだけで、指標を計算する(先読みしない)。
2. その後の1年・3年の、配当込みリターンを求める。
3. 指標ごとに5分位で比べる、アプリのルール(高利回り枠・優良の候補・買い時利回りの線・簡易スコア)ごとに、全体と比べる。

分かること: 株価と配当だけで作れる指標(利回りの過去比・非減配年数・連続増配・株価位置・簡易スコアなど)が、その後のリターンと関係していたか。
分からないこと: ROE・配当性向・PER・PBR・FCFなど、決算の指標。過去の時点の値が、無料では取れないため、検証できない。
限界: 現在上場している銘柄だけが対象(上場廃止になった銘柄は含まない=生存者バイアス)。結果は、実際より良く見える。取引コストや税金は含まない。
"""
import argparse, json, math, time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from . import config, screen
from .metrics import best_streaks

DATA_START = "2005-01-01"       # 取得する株価の開始日(非減配10年を、過去の時点で数えるため、長めに取る)
HISTORY_YEARS = 11              # 最初の検証時点までに、必要な履歴(年)
MIN_TURNOVER = 5e7              # 売買代金(円)。アプリの優良の基準と同じ
YIELD_RANGE = (2.0, 10.0)       # 検証の対象にする利回り(%)。アプリの自動選定と同じ範囲
SCORE_RANGE = (1.5, 12.0)       # 簡易スコアを計算する利回りの範囲(計算の時間を抑える)
HORIZONS = (1, 3)               # その後のリターンを見る期間(年)


# ---------------------------------------------------------------- 時点ごとの指標

def rebalance_dates(first, last, history_years=HISTORY_YEARS, forward_years=1):
    """検証する時点(毎年6/30と12/31)。履歴が足りる最初の時点から、その後1年のデータがある最後の時点まで。"""
    first, last = pd.Timestamp(first), pd.Timestamp(last)
    start = first + pd.DateOffset(years=history_years)
    end = last - pd.DateOffset(years=forward_years)
    out = []
    for y in range(start.year, end.year + 1):
        for m, d in ((6, 30), (12, 31)):
            t = pd.Timestamp(y, m, d)
            if start <= t <= end:
                out.append(t)
    return out


def _naive(df):
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        df = df.copy()
        df.index = idx.tz_localize(None)
    return df


def stock_rows(code, d, dates, with_score=True):
    """1銘柄の、各時点の指標とその後のリターン。時点 t の指標は、t までのデータだけで計算する。"""
    d = _naive(d)
    if "Close" not in d:
        return []
    close = d["Close"].dropna()
    close = close[close > 0]
    if len(close) < 300:
        return []
    div = (d["Dividends"].fillna(0) if "Dividends" in d else pd.Series(0.0, index=d.index))
    div = div[div > 0]
    if div.empty:
        return []
    vol = d["Volume"].reindex(close.index) if "Volume" in d else None
    full = close.index.union(div.index)
    ttm_all = div.reindex(full).fillna(0).rolling("365D").sum()    # 日々の、直近1年の配当
    ttm_c = ttm_all.reindex(close.index)
    yld = ttm_c / close * 100
    ym = yld.groupby(yld.index.to_period("M")).last().dropna()      # 月末の利回り
    div_list = [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in div.items()]
    div_idx = div.index
    rows = []
    for t in dates:
        i = close.index.searchsorted(t, side="right") - 1
        if i < 250:
            continue
        ti = close.index[i]
        if (t - ti).days > 10:   # その時点で、取引がない(上場前・停止など)
            continue
        p = float(close.iloc[i])
        ttm = float(ttm_all.loc[ti])
        if ttm <= 0:
            continue
        y = ttm / p * 100
        row = {"code": code, "date": t, "yield": y}
        # 利回りの過去比: 過去5年の月末の利回りの中で、いまの利回りが何番目か(高い=割安)。t より前の月だけ使う
        hist = ym[ym.index < t.to_period("M")].tail(59).to_numpy()
        if len(hist) >= 35:
            vals = np.append(hist, y)
            row["ypct"] = float((vals <= y).mean())
            row["ydev"] = float((y - vals.mean()) / vals.std()) if vals.std() > 0 else np.nan
        k = div_idx.searchsorted(ti, side="right")
        divs_t = div_list[:k]
        row["inc"], row["nocut"] = best_streaks(divs_t, ti.date())
        j5 = close.index.searchsorted(t - pd.DateOffset(years=5), side="right") - 1
        if j5 >= 0:
            tt5 = float(ttm_all.loc[close.index[j5]])
            if tt5 > 0:
                row["g5"] = (ttm / tt5) ** 0.2 - 1
        ch = close.iloc[:i + 1]
        row["dev200"] = p / float(ch.tail(200).mean()) - 1
        w = ch.tail(250)
        hi, lo = float(w.max()), float(w.min())
        row["dd52"] = p / hi - 1
        row["pos52"] = (p - lo) / (hi - lo) if hi > lo else np.nan
        row["vol"] = float(ch.pct_change().tail(250).std() * math.sqrt(250))
        if vol is not None:
            tv = (ch * vol.iloc[:i + 1]).tail(60).mean()
            row["turnover"] = float(tv) if pd.notna(tv) else np.nan
        if with_score and SCORE_RANGE[0] <= y <= SCORE_RANGE[1]:
            lo_t = ti - pd.DateOffset(years=11)    # 本番の一括取得と同じ、直近11年のデータで計算する
            frame = d.loc[lo_t:ti]
            divs_w = [x for x in divs_t if x[0] >= lo_t.strftime("%Y-%m-%d")]
            row["score"] = screen.proxy_score(close.loc[lo_t:ti], divs_w, frame, ti.date(), row["inc"], row["nocut"])
        # その後の、配当込みリターン(株価の変化+その間に受け取った配当)
        for h in HORIZONS:
            tf = t + pd.DateOffset(years=h)
            if close.index[-1] < tf - pd.Timedelta(days=10):
                continue
            jf = close.index.searchsorted(tf, side="right") - 1
            tj = close.index[jf]
            dsum = float(div[(div.index > ti) & (div.index <= tj)].sum())
            row[f"fwd{h}"] = (float(close.iloc[jf]) + dsum) / p - 1
        rows.append(row)
    return rows


def build_panel(frames, dates, with_score=True):
    rows = []
    for code, d in frames.items():
        try:
            rows += stock_rows(code, d, dates, with_score)
        except Exception as e:
            print(f"  skip {code}: {e}")
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 集計

FEATURES = [
    ("yield", "配当利回り"),
    ("ypct", "利回りの過去比(過去5年の順位。高いほど割安)"),
    ("ydev", "利回りの偏差値(z)"),
    ("nocut", "非減配年数"),
    ("inc", "連続増配年数"),
    ("g5", "配当の5年の伸び(年率)"),
    ("dev200", "200日線との乖離(高いほど上)"),
    ("dd52", "52週高値からの下落率(高いほど高値圏)"),
    ("pos52", "52週レンジの位置(高いほど高値圏)"),
    ("vol", "株価の変動の大きさ(年率)"),
    ("score", "簡易の買い時スコア"),
]


TIERS = ["小", "中", "大"]   # 売買代金の階級(各時点で3等分)


def universe(panel):
    """検証の対象: 利回り2〜10%で、売買代金が足りる銘柄。各時点の、全体の平均との差(超過)を付ける。"""
    u = panel[panel["yield"].between(*YIELD_RANGE) & (panel["turnover"].fillna(0) >= MIN_TURNOVER)].copy()
    u["year"] = u["date"].dt.year
    for h in HORIZONS:
        c = f"fwd{h}"
        if c in u:
            u[c + "_ex"] = u[c] - u.groupby("date")[c].transform("mean")
    if "score" in u:   # スコアの上位20%(各時点で、スコアのある銘柄の中で)
        u["score_rank"] = u.groupby("date")["score"].rank(pct=True)
    if "vol" in u:     # 株価の変動が小さい順(各時点で。0に近いほど、小さい)
        u["vol_rank"] = u.groupby("date")["vol"].rank(pct=True)
    # 規模のそろえ方: 各時点で、売買代金を3等分(小・中・大)。規模の代わりの目安(市場規模のデータは、過去の時点では取れない)
    u["tier"] = pd.qcut(u.groupby("date")["turnover"].rank(pct=True, method="first"), 3, labels=TIERS)
    for h in HORIZONS:
        c = f"fwd{h}"
        if c in u:   # 同じ時点・同じ規模の階級の平均との差(規模の違いによる差を、取り除く)
            u[c + "_exs"] = u[c] - u.groupby(["date", "tier"], observed=True)[c].transform("mean")
    return u


RULES = [  # (名前, 説明, 条件)
    ("全体", "利回り2〜10%・売買代金5,000万円以上(比べる基準)", lambda u: u["yield"] > 0),
    ("高利回り枠", "利回り3〜10%・非減配5年以上(自動選定の高利回り枠)", lambda u: (u["yield"] >= 3) & (u["nocut"] >= 5)),
    ("優良の候補", "非減配10年以上(自動選定の優良の候補)", lambda u: u["nocut"] >= 10),
    ("優良の候補 + 買い時利回り", "優良の候補で、利回りが過去5年の上位30%", lambda u: (u["nocut"] >= 10) & (u["ypct"] >= 0.7)),
    ("優良の候補 + 割高(参考)", "優良の候補で、利回りが過去5年の下位30%", lambda u: (u["nocut"] >= 10) & (u["ypct"] <= 0.3)),
    ("非減配10年以上 + 連続増配3年以上", "増配が続いている優良の候補", lambda u: (u["nocut"] >= 10) & (u["inc"] >= 3)),
    ("利回りが過去比で高い", "利回りが過去5年の上位30%(非減配の条件なし)", lambda u: u["ypct"] >= 0.7),
    ("高利回りだけ", "利回り6〜10%(非減配の条件なし)", lambda u: u["yield"] >= 6),
    ("簡易スコア上位20%", "簡易の買い時スコアが、各時点の上位20%", lambda u: u["score_rank"] >= 0.8),
    ("優良の候補 + スコア上位20%", "優良の候補で、スコア上位20%", lambda u: (u["nocut"] >= 10) & (u["score_rank"] >= 0.8)),
]


RULES2 = [  # 追加検証: 利回りの水準と、非減配年数の組み合わせ
    ("全体", "利回り2〜10%・売買代金5,000万円以上(比べる基準)", lambda u: u["yield"] > 0),
    ("利回り3〜5%", "利回りが3%以上5%未満(非減配の条件なし)", lambda u: (u["yield"] >= 3) & (u["yield"] < 5)),
    ("利回り3〜5% + 非減配5年以上", "", lambda u: (u["yield"] >= 3) & (u["yield"] < 5) & (u["nocut"] >= 5)),
    ("利回り3〜5% + 非減配5〜9年", "", lambda u: (u["yield"] >= 3) & (u["yield"] < 5) & u["nocut"].between(5, 9)),
    ("利回り3〜5% + 非減配10年以上", "優良の候補のうち、利回りが3〜5%", lambda u: (u["yield"] >= 3) & (u["yield"] < 5) & (u["nocut"] >= 10)),
    ("利回り3〜6% + 非減配3〜9年", "", lambda u: (u["yield"] >= 3) & (u["yield"] < 6) & u["nocut"].between(3, 9)),
    ("利回り3〜5% + 非減配5年以上 + 変動小", "株価の変動が、各時点で小さい方の半分", lambda u: (u["yield"] >= 3) & (u["yield"] < 5) & (u["nocut"] >= 5) & (u["vol_rank"] <= 0.5)),
    ("利回り5%以上 + 非減配5年以上", "高利回りの罠かどうか", lambda u: (u["yield"] >= 5) & (u["nocut"] >= 5)),
    ("利回り2〜3% + 非減配10年以上", "低利回りの優良", lambda u: (u["yield"] < 3) & (u["nocut"] >= 10)),
    ("優良の候補 + 利回り3%以上", "", lambda u: (u["nocut"] >= 10) & (u["yield"] >= 3)),
]


def grid(u, horizon=1):
    """利回りの水準(列)×非減配年数(行)ごとの、規模をそろえた超過リターン(のべ件数つき)。"""
    c = f"fwd{horizon}_exs"
    if c not in u:
        return None
    s = u.dropna(subset=[c]).copy()
    ylab = ["2〜3%", "3〜4%", "4〜5%", "5〜6%", "6%以上"]
    nlab = ["0〜4年", "5〜9年", "10年以上"]
    s["yb"] = pd.cut(s["yield"], [0, 3, 4, 5, 6, 99], labels=ylab, right=False)
    s["nb"] = pd.cut(s["nocut"], [-1, 4, 9, 99], labels=nlab)
    g = s.groupby(["nb", "yb"], observed=False)[c].agg(["mean", "size"])
    return ylab, nlab, g


def tier_table(u, rule, horizon=1):
    """1つのルールを、売買代金の階級(小・中・大)ごとに見る。同じ階級の平均との差。"""
    c = f"fwd{horizon}_exs"
    if c not in u:
        return None
    s = u.dropna(subset=[c])
    sel = s[rule(s)]
    out = []
    for t in TIERS:
        x = sel[sel["tier"] == t]
        out.append((t, len(x), float(x[c].mean()) if len(x) else None, float(x[f"fwd{horizon}"].median() - s[s["tier"] == t][f"fwd{horizon}"].median()) if len(x) else None))
    return out


def _pct(x, d=1):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:+.{d}f}%"


def rule_table(u, horizon=1, sub=None, rules=None):
    """ルールごとの成績。等ウェイトで、各時点の平均 → 全時点の平均。「規模をそろえた差」は、同じ規模の階級の平均との差。"""
    c = f"fwd{horizon}"
    if c not in u:
        return []
    base = u.dropna(subset=[c]) if sub is None else sub.dropna(subset=[c])
    out = []
    for name, desc, cond in (rules or RULES):
        try:
            sel = base[cond(base)]
        except KeyError:
            continue
        if sel.empty:
            out.append({"name": name, "desc": desc, "n": 0})
            continue
        per = sel.groupby("date")[c].mean()
        uni = base.groupby("date")[c].mean().reindex(per.index)
        ex = per - uni
        exs = sel.groupby("date")[c + "_exs"].mean() if c + "_exs" in sel else None
        out.append({"name": name, "desc": desc, "n": float(sel.groupby("date").size().mean()), "dates": int(per.size),
                    "mean": float(per.mean()), "median": float(sel[c].median()), "excess": float(ex.mean()),
                    "win": float((ex > 0).mean()), "p10": float(sel[c].quantile(0.10)),
                    "excess_s": float(exs.mean()) if exs is not None else None,
                    "win_s": float((exs > 0).mean()) if exs is not None else None})
    return out


def _rank_ic(s, feature, target):
    """各時点の順位相関(スピアマン)。順位にしてから、ふつうの相関を取る(scipy なしで計算できる)。"""
    out = {}
    for d, g in s.groupby("date"):
        if len(g) >= 30:
            out[d] = g[feature].rank().corr(g[target].rank())
    return pd.Series(out, dtype=float).dropna()


def quintiles(u, feature, horizon=1, suffix="_ex"):
    """指標を、各時点で5分位に分け(Q1=最も低い〜Q5=最も高い)、その後の超過リターンを比べる。suffix="_exs" なら、規模をそろえた超過。"""
    c = f"fwd{horizon}{suffix}"
    if feature not in u or c not in u:
        return None
    s = u.dropna(subset=[feature, c]).copy()
    if len(s) < 200:
        return None
    s["q"] = pd.cut(s.groupby("date")[feature].rank(pct=True), [0, .2, .4, .6, .8, 1.0], labels=False, include_lowest=True)
    per = s.groupby(["date", "q"])[c].mean().unstack("q")
    if per.shape[1] < 5:
        return None
    ic = _rank_ic(s, feature, f"fwd{horizon}")
    spread = (per[4] - per[0]).dropna()
    return {"q": [float(per[k].mean()) for k in range(5)], "spread": float(spread.mean()), "spread_win": float((spread > 0).mean()),
            "ic": float(ic.mean()) if len(ic) else float("nan"), "ic_pos": float((ic > 0).mean()) if len(ic) else float("nan"), "dates": int(len(spread))}


BUCKETS = [  # (指標, 名前, 区切り, ラベル)
    ("nocut", "非減配年数", [-1, 2, 4, 9, 14, 99], ["0〜2年", "3〜4年", "5〜9年", "10〜14年", "15年以上"]),
    ("inc", "連続増配年数", [-1, 0, 2, 5, 9, 99], ["0年", "1〜2年", "3〜5年", "6〜9年", "10年以上"]),
    ("yield", "配当利回り", [0, 3, 4, 5, 6, 8, 10.01], ["2〜3%", "3〜4%", "4〜5%", "5〜6%", "6〜8%", "8〜10%"]),
]


def buckets(u, feature, edges, labels, horizon=1):
    """指標を、決まった区切りで分けて、その後の超過リターンを比べる(年数のような、同じ値が多い指標向け)。"""
    c = f"fwd{horizon}_ex"
    if feature not in u or c not in u:
        return None
    s = u.dropna(subset=[feature, c]).copy()
    s["b"] = pd.cut(s[feature], edges, labels=labels)
    per = s.groupby(["date", "b"], observed=True)[c].mean().unstack("b").reindex(columns=labels)
    n = s.groupby("b", observed=True).size().reindex(labels)
    return [(lab, float(per[lab].mean()) if per[lab].notna().any() else None, int(n[lab]) if pd.notna(n[lab]) else 0,
             float((per[lab].dropna() > 0).mean()) if per[lab].notna().any() else None) for lab in labels]


def report(panel, meta):
    u = universe(panel)
    L = []
    L += ["# 高配当株の指標の検証(バックテスト)", "",
          f"- 対象: 現在上場している銘柄 {meta.get('stocks', '?')} 銘柄のうち、利回り{YIELD_RANGE[0]:g}〜{YIELD_RANGE[1]:g}%・売買代金5,000万円以上の銘柄(のべ {len(u)} 件)",
          f"- 検証する時点: {u['date'].min():%Y-%m-%d} 〜 {u['date'].max():%Y-%m-%d}(毎年6/30と12/31、{u['date'].nunique()}時点)。リターンは、その時点から1年後・3年後までの、配当込みの値",
          "- 各時点で分かっていたデータだけで、指標を計算しています(先読みなし)。比べる基準は、その時点の「全体」の平均です。超過リターン = ルールの平均 − 全体の平均",
          "", "## 読むときの注意(必ずお読みください)", "",
          "- **生存者バイアス**: 現在上場している銘柄だけが対象です。減配や業績不振で上場廃止になった銘柄は含まれないため、結果は、実際より良く見えます。特に、「非減配」の優位性は、過大に出ます。",
          "- **決算の指標は、検証できません**: ROE・配当性向・PER・PBR・FCFなどは、過去の時点の値が、無料では取れません。ここで分かるのは、株価と配当だけで作れる指標(利回りの過去比・非減配・連続増配・株価位置・簡易スコア)です。",
          "- **期間が限られます**: 約10年(アベノミクス後〜コロナ〜2022年以降の上昇)で、半年ごとの時点は、1年のリターンが重なります。独立した結果の数は、見かけの数より、ずっと少ないです。",
          "- 取引コスト・税金は含みません。過去の傾向であって、将来を保証するものではありません。", ""]

    for h in HORIZONS:
        rt = rule_table(u, h)
        if not rt:
            continue
        L += [f"## 1. ルールごとの成績(その後{h}年・配当込み)", "",
              "| ルール | 1時点の平均銘柄数 | 平均リターン | 全体との差 | 全体に勝った時点の割合 | 規模をそろえた差 | 個別銘柄の中央値 | 個別銘柄の下位10% |", "|---|---|---|---|---|---|---|---|"]
        for r in rt:
            if not r.get("n"):
                L.append(f"| {r['name']} | 0 | - | - | - | - | - | - |")
                continue
            base_row = r["name"] == "全体"
            win = "-" if base_row else f"{r['win'] * 100:.0f}%({r['dates']}時点)"
            L.append(f"| {r['name']}<br><small>{r['desc']}</small> | {r['n']:.0f} | {_pct(r['mean'])} | {'-' if base_row else _pct(r['excess'])} | {win} | {'-' if base_row else _pct(r.get('excess_s'))} | {_pct(r['median'])} | {_pct(r['p10'])} |")
        L.append("")
    L += ["「全体との差」が、プラスで、「全体に勝った時点の割合」が、60%を大きく超えるルールは、効いていた可能性があります。50%前後なら、偶然と区別できません。",
          "「規模をそろえた差」は、同じ時点・同じ規模(売買代金を3等分した階級)の銘柄の平均との差です。大型株が多いルールが、大型株の相場だけで勝ち負けしていないかを見ます。", ""]

    for h in HORIZONS:
        rows = []
        for key, label in FEATURES:
            try:
                q = quintiles(u, key, h)
            except Exception as e:
                print(f"  quintiles {key} {h}y failed: {e}")
                q = None
            if q:
                rows.append((label, q))
        if not rows:
            continue
        L += [f"## 2. 指標ごとの比較(5分位。その後{h}年の、全体との差)", "",
              "各時点で、指標の低い順に5つに分け、その後のリターンの、全体との差を比べます。Q5−Q1がプラスなら、「指標が高いほど、その後が良かった」、マイナスなら、逆です。",
              "順位相関(IC)は、指標の順位とその後のリターンの順位の相関(0.05を超えると、弱いながら意味があるとされます)。", "",
              "| 指標 | Q1(低) | Q2 | Q3 | Q4 | Q5(高) | Q5−Q1 | Q5−Q1がプラスの時点 | 順位相関(IC) |", "|---|---|---|---|---|---|---|---|---|"]
        for label, q in rows:
            L.append(f"| {label} | " + " | ".join(_pct(v) for v in q["q"]) + f" | {_pct(q['spread'])} | {q['spread_win'] * 100:.0f}% | {'-' if math.isnan(q['ic']) else format(q['ic'], '+.3f')} |")
        L.append("")

    for h in HORIZONS:
        blocks = []
        for key, name, edges, labels in BUCKETS:
            try:
                b = buckets(u, key, edges, labels, h)
            except Exception as e:
                print(f"  buckets {key} {h}y failed: {e}")
                b = None
            if b:
                blocks.append((name, b))
        if not blocks:
            continue
        L += [f"## 2b. 階級ごとの比較(その後{h}年の、全体との差)", "", "年数や利回りの水準ごとに、その後のリターンの、全体との差を比べます。件数が少ない階級は、ぶれが大きいです。", ""]
        for name, b in blocks:
            L += [f"**{name}**", "", "| 階級 | のべ件数 | 全体との差 | プラスの時点の割合 |", "|---|---|---|---|"]
            L += [f"| {lab} | {n} | {_pct(v)} | {'-' if w is None else f'{w * 100:.0f}%'} |" for lab, v, n, w in b]
            L.append("")

    # 期間ごとの安定性(ルールの、全体との差。その後1年)
    periods = [("2016〜2019年の時点", (2016, 2019)), ("2020〜2022年の時点", (2020, 2022)), ("2023年以降の時点", (2023, 2100))]
    L += ["## 3. 期間ごとの安定性(その後1年の、全体との差)", "",
          "| ルール | " + " | ".join(p[0] for p in periods) + " |", "|---|" + "---|" * len(periods)]
    per_tables = []
    for _, (a, b) in periods:
        sub = u[(u["year"] >= a) & (u["year"] <= b)]
        per_tables.append({r["name"]: r for r in rule_table(u, 1, sub)} if len(sub) else {})
    for name, _, _ in RULES[1:]:
        cells = []
        for t in per_tables:
            r = t.get(name)
            cells.append(_pct(r["excess"]) if r and r.get("n") else "-")
        if any(c != "-" for c in cells):
            L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["", "どの期間でもプラスなら、安定して効いていた可能性があります。期間によって符号が変わるルールは、偶然や、相場の流れの影響かもしれません。", ""]

    # ---- 追加検証: 規模をそろえた比較、利回りと非減配の組み合わせ
    L += ["# 追加検証", "",
          "規模の違い(優良は、大型株が多い)と、利回りの水準・非減配年数の組み合わせを調べます。規模は、各時点の売買代金を3等分(小・中・大)した階級で見ています。",
          "市場規模(時価総額)は、過去の時点の値が取れないため、売買代金で代用しています。", ""]
    for h in HORIZONS:
        rt = rule_table(u, h, rules=RULES2)
        if not rt:
            continue
        L += [f"## 4. 利回りの水準と非減配年数の組み合わせ(その後{h}年・配当込み)", "",
              "| ルール | 1時点の平均銘柄数 | 平均リターン | 全体との差 | 規模をそろえた差 | 全体に勝った時点の割合 | 個別銘柄の中央値 | 個別銘柄の下位10% |", "|---|---|---|---|---|---|---|---|"]
        for r in rt:
            if not r.get("n"):
                L.append(f"| {r['name']} | 0 | - | - | - | - | - | - |")
                continue
            base_row = r["name"] == "全体"
            win = "-" if base_row else f"{r['win'] * 100:.0f}%({r['dates']}時点)"
            L.append(f"| {r['name']} | {r['n']:.0f} | {_pct(r['mean'])} | {'-' if base_row else _pct(r['excess'])} | {'-' if base_row else _pct(r.get('excess_s'))} | {win} | {_pct(r['median'])} | {_pct(r['p10'])} |")
        L.append("")

    for h in HORIZONS:
        gr = grid(u, h)
        if not gr:
            continue
        ylab, nlab, g = gr
        L += [f"## 5. 利回り × 非減配年数(その後{h}年。規模をそろえた差、のべ件数)", "", "| 非減配年数 \\ 利回り | " + " | ".join(ylab) + " |", "|---|" + "---|" * len(ylab)]
        for nb in nlab:
            cells = []
            for yb in ylab:
                try:
                    m, n = g.loc[(nb, yb)]["mean"], int(g.loc[(nb, yb)]["size"])
                except KeyError:
                    m, n = float("nan"), 0
                cells.append("-" if n < 30 or math.isnan(m) else f"{_pct(m)}({n})")
            L.append(f"| {nb} | " + " | ".join(cells) + " |")
        L += ["", "件数が30未満のセルは、「-」にしています。", ""]

    L += ["## 6. 規模の階級ごとの結果(同じ階級の平均との差。その後1年と3年)", "",
          "| ルール | 期間 | 小(売買代金の下位1/3) | 中 | 大(売買代金の上位1/3) |", "|---|---|---|---|---|"]
    for name, rule in (("優良の候補(非減配10年以上)", lambda x: x["nocut"] >= 10), ("高利回り枠(利回り3%以上・非減配5年以上)", lambda x: (x["yield"] >= 3) & (x["nocut"] >= 5)),
                       ("利回り3〜5% + 非減配5年以上", lambda x: (x["yield"] >= 3) & (x["yield"] < 5) & (x["nocut"] >= 5)),
                       ("簡易スコア上位20%", lambda x: x["score_rank"] >= 0.8)):
        for h in HORIZONS:
            try:
                tt = tier_table(u, rule, h)
            except KeyError:
                tt = None
            if tt:
                L.append(f"| {name} | {h}年 | " + " | ".join(f"{_pct(m)}({n})" if m is not None else "-" for _, n, m, _ in tt) + " |")
    L += ["", "カッコ内は、のべ件数です。", ""]

    for h in HORIZONS:
        rows = []
        for key, label in FEATURES:
            try:
                q = quintiles(u, key, h, "_exs")
            except Exception as e:
                print(f"  quintiles(規模をそろえた) {key} {h}y failed: {e}")
                q = None
            if q:
                rows.append((label, q))
        if not rows:
            continue
        L += [f"## 7. 指標ごとの比較(規模をそろえた版。その後{h}年)", "",
              "| 指標 | Q1(低) | Q2 | Q3 | Q4 | Q5(高) | Q5−Q1 | Q5−Q1がプラスの時点 | 順位相関(IC) |", "|---|---|---|---|---|---|---|---|---|"]
        for label, q in rows:
            L.append(f"| {label} | " + " | ".join(_pct(v) for v in q["q"]) + f" | {_pct(q['spread'])} | {q['spread_win'] * 100:.0f}% | {'-' if math.isnan(q['ic']) else format(q['ic'], '+.3f')} |")
        L.append("")

    L += ["## 8. 期間ごとの安定性(その後1年。規模をそろえた差)", "",
          "| ルール | " + " | ".join(p[0] for p in periods) + " |", "|---|" + "---|" * len(periods)]
    per2 = []
    for _, (a, b) in periods:
        sub_u = u[(u["year"] >= a) & (u["year"] <= b)]
        per2.append({r["name"]: r for r in rule_table(u, 1, sub_u, rules=RULES2)} if len(sub_u) else {})
    for name, _, _ in RULES2[1:]:
        cells = []
        for t in per2:
            r = t.get(name)
            cells.append(_pct(r.get("excess_s")) if r and r.get("n") else "-")
        if any(c != "-" for c in cells):
            L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["", "どの期間でもプラスなら、安定して効いていた可能性があります。", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- 実行

def fetch_and_build(codes, dates, batch=100, pause=3.0, with_score=True):
    """銘柄を batch 個ずつ取得して、すぐに指標を計算する(メモリを抑える)。"""
    rows, got = [], 0
    for i in range(0, len(codes), batch):
        chunk = codes[i:i + batch]
        syms = [f"{c}.T" for c in chunk]
        try:
            df = yf.download(syms, start=DATA_START, actions=True, group_by="ticker", auto_adjust=False, threads=True, progress=False)
        except Exception as e:
            print(f"  batch {i} failed: {e}")
            continue
        for c, sym in zip(chunk, syms):
            try:
                r = stock_rows(c, df[sym], dates, with_score)
            except Exception:
                continue
            if r:
                got += 1
                rows += r
        print(f"  {min(i + batch, len(codes))}/{len(codes)} 銘柄を処理(指標を計算できた銘柄: {got})", flush=True)
        time.sleep(pause)
    return pd.DataFrame(rows), got


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=0, help="試し用: 先頭の N 銘柄だけ")
    ap.add_argument("--no-score", action="store_true", help="簡易スコアの検証を省く(速い)")
    ap.add_argument("--out", default="backtest-out")
    ap.add_argument("--from-panel", default="", help="取得し直さず、保存済みの panel.csv.gz からレポートだけ作り直す")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.from_panel:
        panel = pd.read_csv(a.from_panel, parse_dates=["date"])
        md = report(panel, {"stocks": panel["code"].nunique()})
        (out / "backtest-report.md").write_text(md, encoding="utf-8")
        print(md)
        return
    cfg = json.loads(config.SCREENING_PATH.read_text(encoding="utf-8"))
    uni = screen.load_universe(cfg["markets"])
    codes = [c for c, *_ in uni][: a.limit or None]
    print(f"universe: {len(codes)} stocks")
    last = pd.Timestamp(date.today())
    dates = rebalance_dates(DATA_START, last)
    print(f"検証する時点: {len(dates)} ({dates[0]:%Y-%m} 〜 {dates[-1]:%Y-%m})")
    panel, got = fetch_and_build(codes, dates, with_score=not a.no_score)
    if panel.empty:
        raise SystemExit("データを計算できませんでした")
    panel.to_csv(out / "panel.csv.gz", index=False)   # レポートの作成に失敗しても、元データは残す
    md = report(panel, {"stocks": got})
    (out / "backtest-report.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
