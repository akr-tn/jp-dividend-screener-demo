"""配当指標・買い時スコアの計算(取得元に依存しない純粋ロジック)。"""
from datetime import date, timedelta
from bisect import bisect_right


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


def yield_history(prices, divs, years=5):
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


def sma(prices, n):
    if len(prices) < n:
        return None
    return sum(p[1] for p in prices[-n:]) / n


def buy_signal(m):
    """0-100点。根拠付き。投資助言ではなく目安。"""
    score, reasons = 0, []

    def add(pts, ok, text):
        nonlocal score
        if pts:
            score += pts
        reasons.append({"ok": ok, "text": text})

    pct = m.get("yield_percentile")
    if pct is not None:
        pts = 35 if pct >= 70 else 25 if pct >= 50 else 12 if pct >= 30 else 0
        add(pts, pct >= 50, f"利回りは過去5年の上位{100 - pct}%水準(平均 {m['yield_avg5']:.2f}%)")
    per, pbr = m.get("per"), m.get("pbr")
    if per and per > 0:
        add(10 if per <= 15 else 5 if per <= 20 else 0, per <= 15, f"PER {per:.1f}倍(15倍以下で割安目安)")
    if pbr and pbr > 0:
        add(10 if pbr <= 1.5 else 5 if pbr <= 2 else 0, pbr <= 1.5, f"PBR {pbr:.2f}倍(1.5倍以下で割安目安)")
    dev = m.get("ma200_dev")
    if dev is not None:
        add(15 if dev <= -5 else 10 if dev <= 0 else 5 if dev <= 10 else 0, dev <= 0,
            f"株価は200日移動平均比 {dev:+.1f}%")
    po = m.get("payout")
    if po is not None and po > 0:
        add(15 if po <= 60 else 8 if po <= 80 else 0, po <= 60, f"配当性向 {po:.0f}%(60%以下で余力あり)")
    ns = m.get("nocut_years", 0)
    add(15 if ns >= 10 else 8 if ns >= 5 else 0, ns >= 5, f"非減配 {ns}年")
    # 満点(100)が取れない項目欠損時は正規化
    max_pts = (35 if pct is not None else 0) + (10 if per and per > 0 else 0) + (10 if pbr and pbr > 0 else 0) \
        + (15 if dev is not None else 0) + (15 if po is not None and po > 0 else 0) + 15
    norm = round(score / max_pts * 100) if max_pts else 0
    label = "買い時" if norm >= 70 else "検討" if norm >= 50 else "様子見"
    return norm, label, reasons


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
        "yield": cur_yield,
        "ttm_dividend": round(ttm, 2),
        "yield_avg5": round(sum(yv) / len(yv), 3) if yv else None,
        "yield_percentile": percentile(yv, cur_yield) if cur_yield is not None else None,
        "increase_years": inc,
        "nocut_years": nocut,
        "ma200_dev": None,
        **{k: raw["fundamentals"].get(k) for k in ("per", "pbr", "roe", "payout", "eps", "op_margin",
                                                   "revenue_growth", "earnings_growth", "market_cap")},
    }
    ma = sma(prices, 200)
    if ma and px:
        m["ma200_dev"] = round((px / ma - 1) * 100, 2)
    if prices:
        yr = [p[1] for p in prices[-250:]]
        m["high52"], m["low52"] = max(yr), min(yr)
    score, label, reasons = buy_signal(m)
    # 価格推移は週次に間引いて軽量化
    weekly = prices[::5] + ([prices[-1]] if prices and (len(prices) - 1) % 5 else [])
    return {
        "code": raw["code"], "name": raw["name"], "sector": raw.get("sector"),
        "policy": raw.get("policy", ""), "metrics": m,
        "signal": {"score": score, "label": label, "reasons": reasons},
        "annual_dividends": [{"year": y, "dividend": v} for y, v in annual.items()],
        "yield_history": yh, "price_history": weekly,
        "financials": raw.get("financials", []),
        "updated": today.isoformat(),
    }
