"""「ピックアップ」タブの判定(pipeline/testview.py)を、過去のデータで確かめる。登録のいらない、Yahoo のデータだけを使う。手動で動かす(.github/workflows/testcheck.yml)。

アプリの一覧は「5年以上、減配していない」銘柄だけを集めているので、減配した会社が、最初から入っていない。そこで、絞る前の、全上場銘柄で調べる。

調べること(条件は testview のものを、そのまま使う。結果を見て、都合よく変えない):
1. 減配: 決算期 Y までの数字で「長く持てるか」を判定し、翌期(Y+1)と、2期以内に、配当が減ったかを数える。
2. 買い時: 3か月ごとに、その時点までの株価と配当だけで目安株価を計算し、届いていた銘柄の、その後1年・3年の配当込みリターンを、
   同じ日の、同じ条件(非減配10年以上・売買代金)のほかの銘柄と比べる。

限界: 上場廃止になった会社は、入っていない。決算は、直近4〜5期だけ。会社予想・減配リスクの点・四半期の業績は、過去の時点の値がないので、
四半期の代わりに通期の減益を使い、ほかの2つは使わない。取引コスト・税金は含まない。
"""
from __future__ import annotations

import argparse
import json
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median

from . import dividends as dv
from . import testview as tv
from .metrics import CAUSE_EARNINGS_DROP, FINANCIAL_SECTORS, quantile, regular_base

PERIOD = "16y"
REPORT_LAG = 90          # 決算が出そろうまでの日数。この日より後に、判定できたとみなす
BIG_CUT = 0.9            # 1割を超える減配
JUMP = 2.0               # 前の取引日から2倍以上・半分以下。値幅制限があるので、ふつうは起きない。株価データの誤り(分割の調整もれなど)とみなす
BIG_DIV = 0.3            # 株価の3割を超える、1回の配当。同じく、データの誤りとみなす
OLD_YEARS, OLD_Q = 10, 0.80      # いまのタブの目安(直近10年の利回りの、上位2割)


# ------------------------------------------------------------ 取得

def fetch(item):
    import yfinance as yf
    code, name, sector, _ = item
    t = yf.Ticker(f"{code}.T")
    h = t.history(period=PERIOD, auto_adjust=False)
    if h.empty or "Dividends" not in h:
        return None
    day = [i.strftime("%Y-%m-%d") for i in h.index]
    close = [None if c != c else float(c) for c in h["Close"]]
    prices = [(d, c) for d, c in zip(day, close) if c]
    splits = [(d, float(v)) for d, v in zip(day, h["Stock Splits"]) if v and v == v] if "Stock Splits" in h else []
    divs, _ = dv.fix_split_day([(d, float(v)) for d, v in zip(day, h["Dividends"]) if v and v == v], splits)
    if len(prices) < 250 or not divs:
        return None
    turn = [(d, c * float(v)) for d, c, v in zip(day, close, h["Volume"]) if c and v == v]

    def table(df, names):
        out = {}
        for col in df.columns:
            row = {}
            for key, keys in names.items():
                row[key] = next((float(df.at[k, col]) for k in keys if k in df.index and df.at[k, col] == df.at[k, col]), None)
            out[col.strftime("%Y-%m-%d")] = row
        return out

    fin = table(t.financials, {"ni": ["Net Income"]})
    bal = table(t.balance_sheet, {"eq": ["Stockholders Equity", "Common Stock Equity"], "assets": ["Total Assets"], "shares": ["Ordinary Shares Number", "Share Issued"]})
    cf = table(t.cashflow, {"op_cf": ["Operating Cash Flow"]})
    return {"code": code, "name": name, "fin": sector in FINANCIAL_SECTORS, "prices": prices, "divs": divs, "splits": splits,
            "turn": month_mean(turn), "periods": {e: {**r, **bal.get(e, {}), **cf.get(e, {})} for e, r in sorted(fin.items())}}


def month_mean(turn):
    m = defaultdict(list)
    for d, v in turn:
        m[d[:7]].append(v)
    return {k: mean(v) for k, v in m.items()}


# ------------------------------------------------------------ 1. 減配

def at(prices, day):
    i = bisect_right(prices, (day, float("inf"))) - 1
    return prices[i][1] if i >= 0 else None


def turnover(r, day):
    ks = [k for k in sorted(r["turn"]) if k <= day[:7]][-3:]
    return mean(r["turn"][k] for k in ks) if ks else None


def ttm(divs, day):
    lo = (date.fromisoformat(day) - timedelta(days=365)).isoformat()
    return sum(a for d, a in divs if lo < d <= day)


def nocut_at(annual, counts, year):
    a = {y: v for y, v in annual.items() if y <= year}
    if year not in a:
        return None
    return dv.streaks(a, dv.find_skips(a, counts))[1]


def cut_rows(r, today: date, outcome: bool = True):
    """決算期ごとの、判定と、その後の減配。[{code, y, know: 判定できた日, ok: 条件ごと, yield, cut1, big1, cut2}]。
    outcome=False なら、その後がまだ分からない期も含める(買い時の検証で、合格かどうかだけを使う)"""
    ends = sorted(r["periods"])
    if not ends:
        return []
    fy = int(ends[-1][5:7])
    annual, counts = dv.periods(r["divs"], today, fy)
    if annual:
        annual, _ = dv.drop_partial_oldest(annual, counts, False)
    last_done = max(annual, default=0)
    out = []
    for i, end in enumerate(ends):
        y, p = int(end[:4]), r["periods"][end]
        if int(end[5:7]) != fy or not annual.get(y) or (outcome and y + 1 > last_done):
            continue
        know = (date.fromisoformat(end) + timedelta(days=REPORT_LAG)).isoformat()
        px, tn = at(r["prices"], know), turnover(r, know)
        sh = p.get("shares")
        if sh:
            for d, k in r["splits"]:        # 株価・配当は分割後の値なので、株数もそろえる
                if d > end:
                    sh *= k
        dps, ni = annual[y], p.get("ni")
        prev = r["periods"][ends[i - 1]].get("ni") if i else None
        eps = ni / sh if ni is not None and sh else None
        nxt = annual.get(y + 1, 0)
        base = regular_base(annual, y, nxt) or dps
        two = [annual.get(y + 1, 0), annual.get(y + 2, 0)] if y + 2 <= last_done else None
        ok = {
            "10年以上、減配していない": None if (n := nocut_at(annual, counts, y)) is None else n >= tv.MIN_NOCUT,
            "配当性向が70%以下": None if eps is None else eps > 0 and dps / eps * 100 <= tv.MAX_PAYOUT,
            "黒字": None if ni is None else ni > 0 and (prev is None or prev > 0),
            "営業CFが、配当の1.5倍以上": True if r["fin"] else None if p.get("op_cf") is None or not sh else p["op_cf"] / (dps * sh) >= tv.MIN_CASH_COVER,
            "自己資本比率が30%以上": True if r["fin"] else None if not p.get("eq") or not p.get("assets") else p["eq"] / p["assets"] * 100 >= tv.MIN_EQUITY,
            "大きな減益でない": None if ni is None or not prev or prev <= 0 else (ni / prev - 1) * 100 > CAUSE_EARNINGS_DROP,
            "時価総額・売買代金": None if not sh or not px or tn is None else px * sh >= tv.MIN_CAP and tn >= tv.MIN_TURNOVER,
        }
        out.append({"code": r["code"], "y": y, "know": know, "ok": ok, "yield": ttm(r["divs"], know) / px * 100 if px else None,
                    "cut1": nxt < base * 0.999, "big1": nxt < base * BIG_CUT, "cut2": None if two is None else min(two) < base * 0.999})
    return out


def rate(rows):
    n2 = [x for x in rows if x["cut2"] is not None]
    pct = lambda a, k: round(sum(x[k] for x in a) / len(a) * 100, 1) if a else None   # noqa: E731
    return {"n": len(rows), "cut1": pct(rows, "cut1"), "big1": pct(rows, "big1"), "n2": len(n2), "cut2": pct(n2, "cut2")}


def cut_report(rows):
    names = list(rows[0]["ok"])
    ok = lambda x: all(x["ok"].values())   # noqa: E731
    high = [x for x in rows if x["yield"] and x["yield"] >= tv.MIN_YIELD]
    old = [x for x in high if x["ok"][names[0]]]
    groups = {"配当のある全銘柄": rows, "利回り3%以上": high, "利回り3%以上・非減配10年以上": old,
              "長く持てる(合格)": [x for x in rows if ok(x)], "合格・利回り3%以上": [x for x in high if ok(x)], "不合格・利回り3%以上": [x for x in high if not ok(x)]}
    return {"groups": {k: rate(v) for k, v in groups.items()},
            "years": {y: {"pass": rate([x for x in high if x["y"] == y and ok(x)]), "fail": rate([x for x in high if x["y"] == y and not ok(x)])} for y in sorted({x["y"] for x in rows})},
            "each": {c: {"yes": rate([x for x in rows if x["ok"][c] is True]), "no": rate([x for x in rows if x["ok"][c] is False]), "unknown": sum(x["ok"][c] is None for x in rows)} for c in names}}


# ------------------------------------------------------------ 2. 買い時

def broken_days(prices, divs):
    """株価・配当のデータが、壊れているとみられる日"""
    bad = [d for (_, a), (d, b) in zip(prices, prices[1:]) if a <= 0 or b <= 0 or b / a >= JUMP or b / a <= 1 / JUMP]
    return sorted(bad + [d for d, a in divs if (p := at(prices, d)) and a / p > BIG_DIV])


def price_rows(r, today: date):
    """3か月ごとの、目安に届いていたかと、その後のリターン。その時点までの株価と配当だけを使う。"""
    prices, divs = r["prices"], r["divs"]
    ends = sorted(r["periods"])
    fy = int(ends[-1][5:7]) if ends else 3
    months = {}
    for d, c in prices:
        months[d[:7]] = (d, c)
    keys = sorted(months)
    if prices[-1][0][:7] == today.isoformat()[:7]:
        keys = keys[:-1]
    first = date.fromisoformat(prices[0][0]) + timedelta(days=366)
    ys = [(months[k][0], months[k][1], t / months[k][1] * 100, t) for k in keys if date.fromisoformat(months[k][0]) >= first and (t := ttm(divs, months[k][0]))]
    last = prices[-1][0]
    bad = broken_days(prices, divs)
    judged = [(x["know"], all(x["ok"].values())) for x in cut_rows(r, today, outcome=False)]
    out = []
    for i, (d, px, _, t) in enumerate(ys):
        if int(d[5:7]) % 3 or i + 1 < tv.MIN_MONTHS:
            continue
        since = (date.fromisoformat(d) - timedelta(days=round(365.25 * OLD_YEARS))).isoformat()
        if any(since < b <= d for b in bad):        # 目安の計算に使う期間に、壊れた値がある
            continue
        tn = turnover(r, d)
        if tn is None or tn < tv.MIN_TURNOVER:
            continue
        annual, counts = dv.periods([x for x in divs if x[0] <= d], date.fromisoformat(d), fy)
        if annual:
            annual, _ = dv.drop_partial_oldest(annual, counts, False)
        if not annual or dv.streaks(annual, dv.find_skips(annual, counts))[1] < tv.MIN_NOCUT:
            continue
        lo = min(t, regular_base(annual, max(annual), t) or t) if annual[max(annual)] >= t * tv.SPIKE else t
        window = [y for _, _, y, tt in ys[max(0, i + 1 - 12 * tv.YEARS):i + 1] if tt < lo * tv.SPIKE]
        old = [y for _, _, y, _ in ys[max(0, i + 1 - 12 * OLD_YEARS):i + 1]]
        known = [ok for k, ok in judged if k <= d < (date.fromisoformat(k) + timedelta(days=365)).isoformat()]
        past = [c for x, c in months.values() if x <= d][-36:]
        ago = at(prices, (date.fromisoformat(d) - timedelta(days=365)).isoformat())
        five = annual.get(max(annual) - 5)
        row = {"code": r["code"], "d": d[:7], "new": None, "gap": None, "pass": known[-1] if known else None,
               "crash": (px / max(past) - 1) * 100 <= tv.CRASH_3Y or bool(ago and (px / ago - 1) * 100 <= tv.CRASH_1Y),
               "grow": bool(five and (annual[max(annual)] / five) ** 0.2 - 1 >= tv.MIN_GROW / 100), "old": t / quantile(old, OLD_Q) * 100 >= px, "y": lo / px * 100}
        if len(window) >= tv.MIN_MONTHS:
            line = lo / max(quantile(window, tv.QUANTILE), tv.MIN_YIELD) * 100
            row["new"], row["gap"] = line >= px, (line / px - 1) * 100
        for h in (1, 3):
            f = date.fromisoformat(d) + timedelta(days=round(365.25 * h))
            if f.isoformat() <= last and not any(d < b <= f.isoformat() for b in bad):
                row[f"r{h}"] = ((at(prices, f.isoformat()) + sum(a for x, a in divs if d < x <= f.isoformat())) / px - 1) * 100
        out.append(row)
    return out


def gain(rows, pick, h):
    """pick に当てはまる銘柄の、その後 h 年のリターンと、同じ月の全体の平均との差。月ごとに平均してから、月で平均する(件数の多い月に、引っぱられないように)"""
    k, by = f"r{h}", defaultdict(list)
    for x in rows:
        if k in x:
            by[x["d"]].append(x)
    diff, mid, got, years = [], [], [], defaultdict(list)
    for d, xs in by.items():
        s = [x[k] for x in xs if pick(x)]
        if len(s) >= 3 and len(xs) >= 20:
            e = mean(s) - mean(x[k] for x in xs)
            diff.append(e)
            mid.append(median(s) - median(x[k] for x in xs))
            years[d[:4]].append(e)
            got += s
    if not diff:
        return None
    return {"n": len(got), "stocks": len({x["code"] for x in rows if k in x and pick(x)}), "months": len(diff), "mean": round(mean(got), 1), "median": round(median(got), 1),
            "loss": round(sum(v < 0 for v in got) / len(got) * 100, 1), "excess": round(mean(diff), 1), "excess_med": round(mean(mid), 1), "win": round(sum(e > 0 for e in diff) / len(diff) * 100),
            "years": {y: round(mean(v), 1) for y, v in sorted(years.items())}}


def price_report(rows):
    picks = {"全体(非減配10年以上)": lambda x: True, "利回り3%以上": lambda x: x["y"] >= tv.MIN_YIELD, "新しい目安に届いた": lambda x: x["new"] is True,
             "利回り3%以上で、新しい目安に届いていない": lambda x: x["new"] is False and x["y"] >= tv.MIN_YIELD, "いまの目安に届いた": lambda x: x["old"],
             # 厳しくする案。結果を見る前に決めた
             "目安より5%以上安い": lambda x: x["new"] and x["gap"] >= 5, "目安より10%以上安い": lambda x: x["new"] and x["gap"] >= 10,
             "目安に届き、急落していない": lambda x: x["new"] and not x["crash"], "目安に届き、急落している": lambda x: x["new"] and x["crash"],
             "目安に届き、利回り4%以上": lambda x: x["new"] and x["y"] >= 4, "目安に届き、5年の増配が年5%以上": lambda x: x["new"] and x["grow"],
             "目安に届き、急落していない・増配が年5%以上": lambda x: x["new"] and not x["crash"] and x["grow"]}
    judged = [x for x in rows if x["pass"] is not None]
    late = {"判定できる銘柄の全体": lambda x: True, "合格": lambda x: x["pass"], "合格し、目安に届いた": lambda x: x["pass"] and x["new"], "不合格だが、目安に届いた": lambda x: not x["pass"] and x["new"],
            "合格し、目安に届き、急落していない": lambda x: x["pass"] and x["new"] and not x["crash"], "合格し、目安より5%以上安い": lambda x: x["pass"] and x["new"] and x["gap"] >= 5}
    n = sum(x["new"] is not None for x in rows)
    return {"from": min(x["d"] for x in rows), "to": max(x["d"] for x in rows), "hit_new": round(sum(x["new"] is True for x in rows) / n * 100, 1),
            "hit_old": round(sum(x["old"] for x in rows) / len(rows) * 100, 1), "groups": {k: {"y1": gain(rows, f, 1), "y3": gain(rows, f, 3)} for k, f in picks.items()},
            "judged": {k: gain(judged, f, 1) for k, f in late.items()}}


# ------------------------------------------------------------ 実行

def analyze(raws, today: date) -> dict:
    cuts = [x for r in raws for x in cut_rows(r, today)]
    px = [x for r in raws for x in price_rows(r, today)]
    return {"generated": today.isoformat(), "stocks": len(raws), "broken": sum(bool(broken_days(r["prices"], r["divs"])) for r in raws), "cut": cut_report(cuts), "price": price_report(px)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--part", default="0/1", help="全銘柄を分けて取る(例: 0/3 は、3つに分けた1つ目)")
    ap.add_argument("--limit", type=int, default=0, help="試し用: N 銘柄だけ")
    ap.add_argument("--fetch", default="", help="取得した生データの保存先(.jsonl)")
    ap.add_argument("--report", nargs="*", help="生データ(.jsonl)から、集計だけを行う")
    ap.add_argument("--out", default="testcheck.json")
    a = ap.parse_args()
    if a.fetch:
        from . import parallel, screen
        i, n = map(int, a.part.split("/"))
        items = screen.load_universe(["プライム", "スタンダード", "グロース"])[i::n][: a.limit or None]
        got = parallel.map_ordered(lambda it: parallel.with_retry(lambda: fetch(it), it[0]), items, delay_scale=lambda ok, v: 0.5 if ok and v else 0.2)
        bad = [str(v) for ok, v in got if not ok]
        print(f"取得: {len(items)}銘柄、配当のある銘柄 {sum(bool(ok and v) for ok, v in got)}、失敗 {len(bad)} {bad[:3]}")
        with open(a.fetch, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(v, ensure_ascii=False) + "\n" for ok, v in got if ok and v)
        return
    raws = []
    for p in a.report or []:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            r["prices"], r["divs"], r["splits"] = ([tuple(x) for x in r[k]] for k in ("prices", "divs", "splits"))
            raws.append(r)
    text = json.dumps(analyze(raws, date.today()), ensure_ascii=False, separators=(",", ":"))
    Path(a.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
