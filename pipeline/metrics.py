"""配当指標の計算(取得元に依存しない純粋ロジック)。買い時スコアは scoring.py。"""
import math
from datetime import date, timedelta
from bisect import bisect_right

from .classify import resolve_size, style_for
from .scoring import buy_signal


def _d(s):
    return date.fromisoformat(s)


def annual_dividends(divs, today):
    """暦年ごとの配当合計。当年(未確定)は除外。"""
    out = {}
    for ds, amt in divs:
        y = _d(ds).year
        if y < today.year:
            out[y] = out.get(y, 0) + amt
    return {y: round(v, 4) for y, v in sorted(out.items())}


def streaks(annual):
    """(連続増配年数, 非減配年数)。直近の確定年から遡る。"""
    ys = sorted(annual)
    inc = nocut = 0
    for i in range(len(ys) - 1, 0, -1):
        cur, prev = annual[ys[i]], annual[ys[i - 1]]
        if ys[i] - ys[i - 1] != 1:
            break
        if cur > prev * 1.0001:
            inc += 1
        else:
            break
    for i in range(len(ys) - 1, 0, -1):
        cur, prev = annual[ys[i]], annual[ys[i - 1]]
        if ys[i] - ys[i - 1] != 1:
            break
        if cur >= prev * 0.9999:
            nocut += 1
        else:
            break
    return inc, nocut


def ttm_at(divs, at):
    lo = at - timedelta(days=365)
    return sum(a for ds, a in divs if lo < _d(ds) <= at)


YIELD_YEARS = 10   # 利回り推移・平均・買い時ライン・過去比較の対象期間(年)
PRICE_CHART_YEARS = 6   # 画面の株価推移グラフに載せる期間(JSONの大きさを抑える)


def yield_history(prices, divs, years=YIELD_YEARS):
    """月末ごとの(日付, 配当利回り%)。"""
    if not prices:
        return []
    dates = [p[0] for p in prices]
    last = _d(dates[-1])
    out = []
    y, m = last.year - years, last.month
    while (y, m) <= (last.year, last.month):
        ny, nm = (y + (m == 12), m % 12 + 1)
        end = min(date(ny, nm, 1) - timedelta(days=1), last)
        i = bisect_right(dates, end.isoformat()) - 1
        if i >= 0:
            px = prices[i][1]
            t = ttm_at(divs, end)
            if px > 0 and t > 0:
                out.append((end.isoformat(), round(t / px * 100, 3)))
        y, m = ny, nm
    return out


def percentile(values, x):
    if not values:
        return None
    return round(sum(v <= x for v in values) / len(values) * 100)


def dividend_cagr(annual, min_span=3, max_span=5):
    """直近の確定年を基準にした配当の年平均成長率(%)。期間が足りなければ None。"""
    ys = sorted(annual)
    if len(ys) < min_span + 1:
        return None
    last = ys[-1]
    # 基準年: 3〜5年前のうち、最も古く配当が正の年(期間が長いほど安定した成長率になる)
    base = min((y for y in ys if last - max_span <= y <= last - min_span and annual[y] > 0), default=None)
    if base is None:
        return None
    n = last - base
    return round(((annual[last] / annual[base]) ** (1 / n) - 1) * 100, 2)


def earnings_flags(financials):
    """(黒字安定, 直近赤字)。純利益が取れた年が3年未満なら (None, None)。"""
    ni = [r["net_income"] for r in financials if r.get("net_income") is not None]
    if len(ni) < 3:
        return None, None
    return all(v > 0 for v in ni), ni[-1] < 0


def volatility(prices, days=250):
    """直近の日次リターンの標準偏差を年率換算(%)。データ不足なら None。"""
    px = [p[1] for p in prices[-(days + 1):] if p[1] > 0]
    if len(px) < 60:
        return None
    r = [math.log(b / a) for a, b in zip(px, px[1:])]
    mean = sum(r) / len(r)
    sd = math.sqrt(sum((x - mean) ** 2 for x in r) / (len(r) - 1))
    return round(sd * math.sqrt(245) * 100, 1)  # 東証の年間営業日 ≒ 245


def fcf_coverage(fcf, ttm_dividend, shares):
    """フリーCF ÷ 配当総額。配当総額 = 1株配当 × 発行済株式数。算出できなければ None。"""
    if fcf is None or not shares or not ttm_dividend:
        return None
    total = ttm_dividend * shares
    return round(fcf / total, 2) if total > 0 else None


MIN_BUY_LINE_POINTS = 24   # 買い時ラインの算出に必要な月数(2年分)
BUY_LINE_QUANTILE = 0.70   # 過去の利回りの上位30%(=70パーセンタイル)


def quantile(values, q):
    """線形補間の分位点。values が空なら None。"""
    if not values:
        return None
    v = sorted(values)
    pos = q * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def buy_line(yield_values, ttm_dividend, price):
    """買い時の目安: (買い時利回り%, 買い時株価, 買い時まで下がる必要のある率%)。

    買い時利回り = その銘柄の過去10年(履歴が短ければ取得できた期間)の月末利回りの上位30%ライン(70パーセンタイル)。
    買い時株価   = 直近12ヶ月の配当 ÷ 買い時利回り(配当が変わらない前提)。
    買い時まで   = (現在株価 ÷ 買い時株価 − 1)を「下がる必要がある率」にしたもの。0以下なら既に買い時圏。
    履歴が短い(24ヶ月未満)場合や配当がない場合は (None, None, None)。
    """
    if len(yield_values) < MIN_BUY_LINE_POINTS or not ttm_dividend or not price:
        return None, None, None
    y = quantile(yield_values, BUY_LINE_QUANTILE)
    if not y or y <= 0:
        return None, None, None
    target = ttm_dividend / (y / 100)
    return round(y, 3), round(target, 1), round((1 - target / price) * 100, 1)


def sma(prices, n):
    if len(prices) < n:
        return None
    return sum(p[1] for p in prices[-n:]) / n


def build(raw, today=None):
    """raw -> 画面用データ。"""
    today = today or date.today()
    prices, divs = raw["prices"], raw["dividends"]
    px = prices[-1][1] if prices else None
    ttm = ttm_at(divs, today)
    annual = annual_dividends(divs, today)
    inc, nocut = streaks(annual)
    yh = yield_history(prices, divs)
    yv = [v for _, v in yh]
    cur_yield = round(ttm / px * 100, 3) if px and ttm else None
    m = {
        "price": px,
        "price_date": prices[-1][0] if prices else None,   # 株価の時点(最終取引日)
        "yield": cur_yield,
        "ttm_dividend": round(ttm, 2),
        "yield_avg": round(sum(yv) / len(yv), 3) if yv else None,
        "yield_years": min(YIELD_YEARS, round(len(yv) / 12, 1)) if yv else None,   # 平均・パーセンタイル・買い時ラインの実際の対象年数
        "yield_percentile": percentile(yv, cur_yield) if cur_yield is not None else None,
        "increase_years": inc,
        "nocut_years": nocut,
        "ma200_dev": None,
        "dividend_cagr": dividend_cagr(annual),
        "annual_years": len(annual),
        **{k: raw["fundamentals"].get(k) for k in ("per", "pbr", "roe", "payout", "eps", "op_margin",
                                                   "revenue_growth", "earnings_growth", "market_cap",
                                                   "debt_to_equity", "current_ratio", "fcf")},
        "volatility": volatility(prices),
        "avg_turnover": raw.get("avg_turnover"),
        "per_vs_sector": None,
        "pbr_vs_sector": None,
    }
    m["buy_yield"], m["buy_price"], m["to_buy_pct"] = buy_line(yv, ttm, px)
    m["fcf_coverage"] = fcf_coverage(m["fcf"], ttm, raw["fundamentals"].get("shares"))
    ma = sma(prices, 200)
    if ma and px:
        m["ma200_dev"] = round((px / ma - 1) * 100, 2)
    if prices:
        yr = [p[1] for p in prices[-250:]]
        m["high52"], m["low52"] = max(yr), min(yr)
        if px and m["high52"] > m["low52"]:
            m["pos52"] = round((px - m["low52"]) / (m["high52"] - m["low52"]) * 100, 1)
    m["earnings_stable"], m["latest_loss"] = earnings_flags(raw.get("financials", []))
    signal = buy_signal(m)
    # 価格推移は週次に間引いて軽量化
    cutoff = (today - timedelta(days=365 * PRICE_CHART_YEARS)).isoformat()
    recent = [p for p in prices if p[0] >= cutoff]
    weekly = recent[::5] + ([recent[-1]] if recent and (len(recent) - 1) % 5 else [])
    size, size_basis = resolve_size(raw.get("size"), m.get("market_cap"))
    return {
        "code": raw["code"], "name": raw["name"], "sector": raw.get("sector"),
        "size": size, "size_basis": size_basis,                       # 大型/中型/小型 とその根拠(TOPIX or 時価総額)
        "style": style_for(raw.get("sector"), raw.get("style")),      # ディフェンシブ/景気敏感/中間(業種+個別上書き)
        "policy": raw.get("policy", ""), "metrics": m,
        "signal": signal,
        "annual_dividends": [{"year": y, "dividend": v} for y, v in annual.items()],
        "yield_history": yh, "price_history": weekly,
        "financials": raw.get("financials", []),
        "updated": today.isoformat(),
    }
