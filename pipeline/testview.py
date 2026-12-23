"""「ピックアップ」タブのデータ(public/data/test_view.json)。いまの判定・目安株価とは別に、長期保有向きで、いま安い銘柄を選ぶ。ほかのタブ・通知・採点には使わない。

考え方: 「長く持てるか」(合格・不合格)と「今安いか」(目安株価に届いたか)を、別々に判定する。
1つの点数に混ぜると、割安さが、実績の短さや業績の悪化を補ってしまうため。両方を満たしたときだけ「買い時」にする。

- 長く持てるか: CONDITIONS を、すべて満たすこと。取れない指標は「確認できない」で、合格にしない。
- 目安株価 = 今期の1株配当 ÷ 目安利回り。
  - 今期の1株配当: 会社予想(決算短信)。なければ、直近12か月の実績と見込み・Yahooの予想のうち、いちばん低い額(高く見積もらないため)。
  - 目安利回り: 直近5年の月末の利回りの、高い方から1割の線。ただし3%以上。特別配当などで配当が今より25%以上多かった月は、除く。
- 今安いか: 株価が目安株価以下で、PERかPBRのどちらかが、自分の過去の中央値以下(どちらも取れないときは、確かめられないので買い時にしない)。
  そのうえで、急落中の銘柄と、5年の増配が年5%未満の銘柄は、除く(過去のデータの検証で、効いた条件。testcheck.py)。

しきい値は、いまのデータで絞れる数を見て決めた仮の値。検証の結果と限界は、README の「ピックアップのタブ」。
実行: python -m pipeline.testview(コミット済みの public/data から作り直す。普段は、write_dataset が毎回作る)
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from .dividends import regular
from .metrics import _ordinary_base, _profit_dropped, _tanshin, price_on, quantile, regular_base
from .risk import forecast_cut

YEARS = 5                 # 目安利回りに使う年数
MIN_MONTHS = 36           # これより月数が少ないときは、目安を出さない
QUANTILE = 0.90           # 高い方から1割
MIN_YIELD = 3.0           # 目安利回りの下限(%)
SPIKE = 1.25              # 配当が、今期の額のこれ以上だった月は、特別配当などと見て除く
NEAR_PCT = 5.0            # 目安株価まで、あとこれ以内(%)の下落なら「あと少し」
CRASH_3Y, CRASH_1Y = -30.0, -25.0      # 急落中とみる線: 3年の高値から・1年前から(%)
MIN_GROW = 5.0            # 5年の増配の、年率(%)

MIN_NOCUT = 10
MAX_PAYOUT = 70
MIN_CASH_COVER = 1.5
MIN_EQUITY = 30
MIN_CAP = 500e8
MIN_TURNOVER = 3000e4

BUY, NEAR, WAIT, NG = "buy", "near", "wait", "ng"


def _num(v, form):
    return "確認できない" if v is None else form.format(v)


def conditions(s: dict, m: dict) -> list[tuple[str, bool | None, str]]:
    """長く持てるかの条件 → [(名前, 満たすか(確認できないときは None), 値)]"""
    fin = bool(m.get("is_financial"))
    level = (s.get("cut_risk") or {}).get("level")
    nocut, payout, cash, eq = m.get("nocut_years"), m.get("payout"), m.get("cash_div_cover"), m.get("equity_ratio")
    cap, turn, stable = m.get("market_cap"), m.get("avg_turnover"), m.get("earnings_stable")
    est, fy = m.get("est_dividend"), m.get("fy_base")
    company = m.get("est_src") == "company"
    cut = forecast_cut(m) is not None or bool(company and est is not None and fy and est < fy * 0.999)
    q = m.get("quarter_yoy") or {}
    ni = {} if q.get("stale") else (q.get("items") or {}).get("net_income") or {}
    has_q = bool(ni) or m.get("earnings_growth") is not None
    size_ok = None if cap is None or turn is None else cap >= MIN_CAP and turn >= MIN_TURNOVER
    return [
        (f"{MIN_NOCUT}年以上、減配していない", None if nocut is None else nocut >= MIN_NOCUT, _num(nocut, "{}年")),
        ("今期が、減配の予想でない", False if cut else True if est else None,
         "減配の予想" if cut else "確認できない" if not est else "会社予想で確認" if company else "会社予想がなく、実績とYahooで確認"),
        ("減配リスクが「低」", None if level is None else level == "低", level or "確認できない"),
        (f"配当性向が{MAX_PAYOUT}%以下", None if payout is None else 0 < payout <= MAX_PAYOUT, _num(payout, "{:.0f}%")),
        ("黒字が続いている", False if m.get("latest_loss") else None if stable is None else bool(stable),
         "直近の期が赤字" if m.get("latest_loss") else "確認できない" if stable is None else "黒字" if stable else "赤字の期がある"),
        (f"営業CFが、配当の{MIN_CASH_COVER}倍以上", True if fin else None if cash is None else cash >= MIN_CASH_COVER,
         "金融業は対象外" if fin else _num(cash, "{:.1f}倍")),
        (f"自己資本比率が{MIN_EQUITY}%以上", True if fin else None if eq is None else eq >= MIN_EQUITY, "金融業は対象外" if fin else _num(eq, "{:.0f}%")),
        ("直近の四半期が、大きな減益でない", None if not has_q else not _profit_dropped(m),
         f"純利益 前年比{ni['pct']:+.0f}%" if ni.get("pct") is not None else ni.get("kind") or _num(m.get("earnings_growth"), "利益成長 {:+.0f}%")),
        ("時価総額500億円以上・売買代金3,000万円以上", size_ok,
         "確認できない" if size_ok is None else f"{cap / 1e8:,.0f}億円・1日{turn / 1e4:,.0f}万円"),
    ]


def dividend_base(m: dict, annual: dict) -> tuple[float | None, str]:
    """目安株価に使う、今期の1株配当 → (額, 出どころ)。確かめられないときは (None, 理由)。
    出どころ: company(会社予想)/ special(一度きりの配当が混ざっているとみて、続くとみられる額)/ low(実績・見込み・Yahooの予想の、いちばん低い額)"""
    if m.get("est_src") == "company":
        cut = forecast_cut(m)
        if not m.get("est_dividend") or (cut and cut["split"]):      # 無配の予想・株式分割かもしれないときは、目安を出さない
            return None, "会社予想の配当が0円か、株式分割の可能性があり、額を確かめられない"
        if m.get("reg_dividend"):
            return m["reg_dividend"], "special"
        return round(m["est_dividend"] - (m.get("fwd_extra") or 0), 4), "company"
    fwd, ttm = m.get("fwd_dps"), m.get("ttm_dividend")
    if m.get("reg_dividend"):
        return m["reg_dividend"], "special"
    if m.get("fwd_warn") and fwd and ttm and fwd < ttm:
        return None, "Yahooの予想の配当が、実績より大幅に低く、どちらが正しいか確かめられない"
    last = [annual[y] for y in sorted(annual)[-2:] if annual[y] > 0]
    if ttm and not fwd and last and ttm >= min(last) * SPIKE:
        return None, "配当が大きく増えたが、続くかを確かめられる予想がない"
    c = [ttm, m.get("est_dividend"), None if m.get("fwd_warn") else fwd]
    if m.get("fy_base") and m.get("fy_dividend") and m["fy_base"] < m["fy_dividend"]:      # 前期が、特別配当らしく多い
        c.append(m["fy_base"])
    c = [v for v in c if v]
    return (min(c), "low") if c else (None, "配当の額が取れない")


def target(m: dict, yields: list, prices: list, annual: dict) -> tuple[dict | None, str | None]:
    """目安株価。{dv: 1株配当, src, y: 目安利回り, floor: 下限の3%を使ったか, px: 目安株価, drop: あと何%下がれば届くか(0以下なら届いている), months}。
    出せないときは (None, 理由)"""
    dv, src = dividend_base(m, annual)
    px = m.get("price")
    if not dv or not px:
        return None, src if px else "株価が取れない"
    ys = []
    for day, y in yields[-12 * YEARS:]:
        p = price_on(prices, day)
        if p and y * p / 100 >= dv * SPIKE:
            continue
        ys.append(y)
    if len(ys) < MIN_MONTHS:
        return None, f"比べられる利回りの履歴が、{MIN_MONTHS // 12}年分に足りない"
    line = quantile(ys, QUANTILE)
    y = max(line, MIN_YIELD)
    tp = dv / y * 100
    return {"dv": round(dv, 2), "src": src, "y": round(y, 2), "floor": line < MIN_YIELD, "px": round(tp, 1),
            "drop": round((1 - tp / px) * 100, 1), "now": round(dv / px * 100, 2), "months": len(ys)}, None


def holds(m: dict, prices: list, annual: dict) -> list[str]:
    """目安に届いても、買い時にしない理由。過去のデータの検証(testcheck.py)で、効いたものだけ: ①急落中でない ②5年の増配が年5%以上"""
    out = []
    px, day = m.get("price"), m.get("price_date")
    if px and day and prices:
        end = date.fromisoformat(day)
        high = max((p for d, p in prices if (end - date.fromisoformat(d)).days <= 1096), default=px)
        ago = price_on(prices, (end - timedelta(days=365)).isoformat())
        if (r := (px / max(high, px) - 1) * 100) <= CRASH_3Y:
            out.append(f"急落中(3年の高値から{-r:.0f}%安い)")
        elif ago and (r := (px / ago - 1) * 100) <= CRASH_1Y:
            out.append(f"急落中(1年前から{-r:.0f}%安い)")
    y = max(annual, default=None)
    was = annual.get(y - 5) if y else None
    if not was:
        out.append("5年の増配を確かめられない")
    else:
        now = min(annual[y], m.get("reg_dividend") or annual[y])        # 一度きりの配当は、増配に数えない
        g = ((now / was) ** 0.2 - 1) * 100
        if g < MIN_GROW:
            out.append(f"増配が遅い(5年で年{g:.1f}%)")
    return out


def judge(s: dict, detail: dict) -> dict:
    """1銘柄の判定。st: buy(買い時)/ near(あと少し)/ wait(長く持てるが、まだ安くない)/ ng(長期保有の条件を満たさない)"""
    m = dict(s.get("metrics") or {})
    annual = {a["year"]: a["dividend"] for a in detail.get("annual_dividends") or []}
    if not m.get("fy_base") and m.get("fy_year") and m.get("est_dividend") is not None:      # 古い一覧には、fy_base がない
        m["fy_base"] = regular_base(annual, m["fy_year"], m["est_dividend"])
    if "reg_src" not in m:        # 古い一覧には、続く配当の計算がない
        m["reg_dividend"], m["reg_src"] = regular(annual, m.get("ttm_dividend"), m["est_dividend"] if m.get("est_src") == "company" else m.get("fwd_dps"),
                                                  m.get("div_cal"), m.get("fy_month"), None, None)
    cond = conditions(s, m)
    t, no = target(m, detail.get("yield_history") or [], detail.get("price_history") or [], annual)
    vs = [v for v in (m.get("per_vs_self"), m.get("pbr_vs_self")) if v is not None]
    cheap = None if not vs else min(vs) <= 1
    hold = holds(m, detail.get("price_history") or [], annual)
    if not all(ok for _, ok, _ in cond):
        st = NG
    elif t and t["px"] >= m["price"]:
        st = BUY if cheap and not hold else WAIT
    elif t and t["drop"] <= NEAR_PCT and not hold:
        st = NEAR
    else:
        st = WAIT
    return {"st": st, "ok": [ok for _, ok, _ in cond], "v": [v for _, _, v in cond], "t": t, "no": no,
            "per": m.get("per_vs_self"), "pbr": m.get("pbr_vs_self"), "cheap": cheap, "hold": hold}


def build(stocks: list[dict], details: dict, prev: dict | None = None) -> dict:
    """test_view.json の中身。since = いまの状態(st)になった、株価の日付。前回と同じ状態なら、前回の日付を引き継ぐ"""
    old = (prev or {}).get("stocks") or {}
    out = {}
    for s in stocks:
        r = judge(s, details.get(s["code"]) or {})
        p = old.get(s["code"]) or {}
        r["since"] = p["since"] if p.get("st") == r["st"] and p.get("since") else (s.get("metrics") or {}).get("price_date")
        out[s["code"]] = r
    return {"conditions": [name for name, _, _ in conditions({}, {})],
            "rules": {"years": YEARS, "top_pct": round((1 - QUANTILE) * 100), "min_yield": MIN_YIELD, "near_pct": NEAR_PCT, "crash_3y": -CRASH_3Y, "crash_1y": -CRASH_1Y, "min_grow": MIN_GROW}, "stocks": out}


def write(path, stocks: list[dict], details: dict, carry: bool) -> None:
    prev = None
    if carry:
        try:
            prev = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    path.write_text(json.dumps(build(stocks, details, prev), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def refresh(s: dict, detail: dict, rec: dict | None) -> None:
    """コミット済みの一覧(続く配当の計算より前に作られたもの)に、決算短信の内訳を当てはめる。次の更新からは、metrics.build が計算する"""
    m = s["metrics"]
    if "reg_src" in m or not m.get("fy_year"):
        return
    annual, fy = {a["year"]: a["dividend"] for a in detail.get("annual_dividends") or []}, m["fy_year"] + 1
    rec, plan = _tanshin(rec, {str(fy): {"annual": m["est_dividend"], "t": ""}} if m.get("est_src") == "company" else {}, annual, m.get("ttm_dividend"))
    if str(fy) in plan:
        m["est_src"], m["est_dividend"] = "company", plan[str(fy)]["annual"]
    elif m.get("est_src") == "company":
        m["est_src"], m["est_dividend"] = "estimate", m.get("ttm_dividend")
    m["fy_base"] = regular_base(annual, fy - 1, m.get("est_dividend") or 0)
    _ordinary_base(m, rec, {"fy": fy})
    m["reg_dividend"], m["reg_src"] = regular(annual, m.get("ttm_dividend"), m["est_dividend"] if m["est_src"] == "company" else m.get("fwd_dps"), m.get("div_cal"), m["fy_month"], rec, fy)


def main() -> None:
    from . import breakdown, config
    stocks = json.loads(config.DATA_PATH.read_text(encoding="utf-8"))["stocks"]
    details = {s["code"]: json.loads((config.detail_dir() / f"{s['code']}.json").read_text(encoding="utf-8")) for s in stocks}
    parts = breakdown.load(config.BREAKDOWN_PATH)
    for s in stocks:
        refresh(s, details[s["code"]], parts.get(s["code"]))
    write(config.test_view_path(), stocks, details, carry=True)


if __name__ == "__main__":
    main()
