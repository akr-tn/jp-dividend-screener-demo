"""配当指標の計算(取得元に依存しない純粋ロジック)。買い時スコアは scoring.py。"""
import calendar
import math
from collections import Counter
from datetime import date, timedelta
from bisect import bisect_right

from .classify import resolve_size, style_for
from . import dividends as dividend_calc
from . import earnings
from .more import build_more
from .config import quality_criteria
from .checklist import build_checklist
from .cutrisk import cut_risk
from .dataquality import data_quality
from .extras import build_extras
from .risk import risk_warnings
from .trends import build_trends
from .scoring import buy_signal
from .technical import build_technical, rsi
from . import board


WEEK = 5     # 画面のグラフは、5営業日(1週間)ごとに間引く


def weekly(series):
    """日次の系列を、5営業日ごとに間引く(最新の点は必ず残す)。グラフのデータを軽くするため。"""
    return series[::WEEK] + ([series[-1]] if series and (len(series) - 1) % WEEK else [])


def _d(s):
    return date.fromisoformat(s)


def fiscal_month(financials):
    """決算期の末月(1〜12)。決算データの期末日で最も多い月。取れなければ12(暦年)。"""
    months = []
    for f in financials or []:
        try:
            months.append(_d(f["period_end"]).month)
        except Exception:
            pass
    return Counter(months).most_common(1)[0][0] if months else 12


def annual_dividends(divs, today, fy_month=12):
    """決算期ごとの配当合計。終わっていない決算期は除外する。

    決算期の末月が fy_month(3月決算なら3)。配当は権利落ち日で振り分ける(3月末の権利は、その決算期)。
    暦年で数えると、中間配当(9月)と期末配当(3月)の増配のタイミングで、合計が横ばいに見える年ができ、
    増配が続いている会社でも、連続増配が途切れてしまうため。fy_month=12 なら暦年と同じ。
    ラベルは、決算期の末日がある年。
    """
    out = {}
    for ds, amt in divs:
        d = _d(ds)
        y = d.year if d.month <= fy_month else d.year + 1
        if date(y, fy_month, calendar.monthrange(y, fy_month)[1]) < today:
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


def history_truncated(divs, prices):
    """配当の履歴が、株価の取得期間(約11年)の端で切られているか。

    切られているとき、いちばん古い決算期の配当は、期の途中からの分しか入っておらず、実際より少ない。
    それを基準にすると、次の期が「増配」に見えて、連続増配・非減配が1年分、水増しされる。
    配当の履歴が、株価の取得期間の始まりより、1年以上さかのぼれていれば、切られていない(全期間を取れている)。
    """
    if not divs or not prices:
        return False
    return min(d[0] for d in divs) >= (_d(prices[0][0]) - timedelta(days=TRUNCATION_MARGIN_DAYS)).isoformat()


OVERRIDES = dividend_calc.load_overrides()   # 銘柄ごとの配当の数え方の補正(dividend_overrides.json)
TRUNCATION_MARGIN_DAYS = 400   # 株価の始まりより、これ以上前の配当があれば、配当は、全期間を取れている


def best_streaks(divs, today):
    """決算月がわからないとき(一括スクリーニング)用。12通りの決算月で数え、連続増配・非減配のそれぞれの最大を返す(候補を漏らさないための、甘めの概算)。"""
    inc = nocut = 0
    for m in range(1, 13):
        i, n = streaks(annual_dividends(divs, today, m))
        inc, nocut = max(inc, i), max(nocut, n)
    return inc, nocut


EDGE_DAYS = 21   # 窓の古い端から、この日数以内の配当は、「新しい配当と同じ回の、1年前の分」かもしれないとみなす(ttm_sorted)


def ttm_sorted(dord, amts, at_ord):
    """直近12か月(at の365日前の翌日〜at)の配当の合計。dord=配当の日(toordinal。昇順)、amts=その額。
    配当の日は、毎年数日ずれる(2025-12-22 の次が 2026-12-21 など)。新しい配当が出た日に、1年前の同じ回の分が、まだ窓に残っていて、
    1年に払う回数(N)より多く入ると、利回りが一時的に、N+1回分で出てしまう(グラフの尖り・「買い時」の見かけの判定)。
    そこで、窓に N 回より多く入っていて、いちばん古い配当が、窓の古い端から EDGE_DAYS 日以内で、しかも最新の配当との間隔が、
    ほぼ1年(365日-EDGE_DAYS 日以上)なら、同じ回の1年前の分とみなして、外す。
    窓の途中にある特別配当などは、そのまま数える(特別配当で回数が増えても、次の回がまだ来ていないときは、外さない)。N は、直近の配当の間隔の中央値から出す(四半期なら約91日→4回)。
    配当が3回に満たないとき(上場・分配の開始から日が浅い)は、何も外さない。"""
    lo = at_ord - 365
    hi = bisect_right(dord, at_ord)
    first = bisect_right(dord, lo)
    recent = dord[max(0, hi - 9):hi]
    gaps = sorted(b - a for a, b in zip(recent, recent[1:]) if b > a)
    if len(recent) >= 3 and gaps:
        n = max(1, round(365 / gaps[len(gaps) // 2]))
        while hi - first > n and dord[first] <= lo + EDGE_DAYS and dord[hi - 1] - dord[first] >= 365 - EDGE_DAYS:
            first += 1
    return sum(amts[first:hi])


def ttm_at(divs, at, rate=None):
    """直近12か月の配当の合計(窓の端の重複は外す。ttm_sorted)。rate(日付→円/ドル)を渡すと、受け取った日(権利落ち日)の為替で、円に換算して足す"""
    sd = sorted((ds, a * (rate(ds) if rate else 1)) for ds, a in divs)
    return ttm_sorted([_d(ds).toordinal() for ds, _ in sd], [a for _, a in sd], at.toordinal())


def div_cal(divs, at):
    """直近12か月の配当を、権利落ち日の月ごとに合計する。[[月(1〜12), 1株あたりの額], ...](月の順)。
    保有の「配当カレンダー」で、年間配当を、月に割り振る比率として使う(額そのものではなく、月ごとの割合)"""
    lo = at - timedelta(days=365)
    by: dict[int, float] = {}
    for ds, a in divs:
        d = _d(ds)
        if lo < d <= at:
            by[d.month] = by.get(d.month, 0.0) + a
    return [[mo, round(v, 4)] for mo, v in sorted(by.items())]


# 利回りが高く見える理由の見分け方。①増配で配当が増えた ②業績悪化・不祥事などで株価が大きく下がった
CAUSE_RAISE_PCT = 10.0      # 直近の決算期の配当が、前の期より10%以上増えた → 増配
CAUSE_DROP_1Y_PCT = -25.0   # 1年前より株価が25%以上下がった → 株価の大幅下落
CAUSE_DROP_FROM_HIGH = -30.0   # 直近3年の高値から30%以上下がった → 株価の大幅下落(優良でも、30%以上下落した銘柄は、その後の減配が多かった)
CAUSE_EARNINGS_DROP = -20.0   # 利益成長がこれ以下なら、業績悪化の兆候


def price_change_1y(prices, today):
    """1年前の終値と比べた、今の株価の変化率(%)。1年分の履歴がなければ None。"""
    if not prices:
        return None
    cutoff = (today - timedelta(days=365)).isoformat()
    if prices[0][0] > (today - timedelta(days=365 - 14)).isoformat():
        return None   # 1年(2週間の余裕あり)に満たない
    past = [p for p in prices if p[0] <= cutoff]
    base = past[-1][1] if past else prices[0][1]
    return round((prices[-1][1] / base - 1) * 100, 1) if base else None


def dividend_change_fy(annual):
    """直近の決算期の年間配当が、前の期から何%変わったか。2期分なければ None。"""
    ys = sorted(annual)
    if len(ys) < 2 or ys[-1] - ys[-2] != 1 or not annual[ys[-2]]:
        return None
    return round((annual[ys[-1]] / annual[ys[-2]] - 1) * 100, 1)


def yield_cause(div_chg, price_chg, drawdown):
    """利回りの背景。"increase"(増配) / "drop"(株価の大幅下落) / "both"(両方) / None。"""
    raised = div_chg is not None and div_chg >= CAUSE_RAISE_PCT
    dropped = (price_chg is not None and price_chg <= CAUSE_DROP_1Y_PCT) or (drawdown is not None and drawdown <= CAUSE_DROP_FROM_HIGH)
    return "both" if raised and dropped else "increase" if raised else "drop" if dropped else None


def _profit_dropped(m):
    """直近の四半期の純利益が、前年より大きく減ったか(赤字を含む)。自分で計算した前年同期比を優先し、取れない・古いときだけ、Yahooの利益成長を使う
    (Yahooの値は、-100%など、四半期の数字と合わないことがある)。"""
    q = m.get("quarter_yoy") or {}
    ni = (q.get("items") or {}).get("net_income") or {}
    if ni and not q.get("stale"):
        if ni.get("kind") in ("赤字転落", "赤字継続"):
            return True
        if ni.get("pct") is not None:
            return ni["pct"] <= CAUSE_EARNINGS_DROP
        return False
    g = m.get("earnings_growth")
    return g is not None and g <= CAUSE_EARNINGS_DROP


def drop_has_weakness(m):
    """株価の下落に、業績・配当の悪化の兆候が重なるか(赤字、大きな減益、直近の減配)。不祥事などは判定できない。"""
    return bool(m.get("latest_loss") or _profit_dropped(m)
                or (m.get("nocut_years", 0) < 3 and m.get("annual_years", 0) >= 4))


YIELD_YEARS = 10   # 利回り推移・平均・買い時ライン・過去比較の対象期間(年)
PRICE_CHART_YEARS = 6   # 画面の株価推移グラフに載せる期間(JSONの大きさを抑える)


def yield_history(prices, divs, years=YIELD_YEARS, rate=None, freq="month", skip_warmup=False):
    """(日付, 配当利回り%)の推移。freq: "month"=月末ごと / "week"=週ごと(その週の最後の営業日) / "day"=営業日ごと。
    rate(日付→円/ドル)を渡すと、円建て: 直近12か月の配当は、受け取った日の為替で円に換算し、
    株価は、その日の為替で円に換算する(ドル建ての利回りと、為替の動きの分だけ違う)。日付は、ドル建てと同じ。
    skip_warmup=True: 最初の配当から12か月たつまでの点は、出さない。上場して1年たたないうちは、直近12か月の窓に、配当が
    1回分しか入っていない(0.5%→5%と、階段状に立ち上がる)ので、利回りが実際より低く出るため。"""
    if not prices:
        return []
    dates = [p[0] for p in prices]
    last = _d(dates[-1])
    sd = sorted((ds, a * (rate(ds) if rate else 1)) for ds, a in divs)
    ddates = [ds for ds, _ in sd]
    dord = [_d(ds).toordinal() for ds in ddates]
    amts = [a for _, a in sd]

    def ttm(end: date) -> float:
        return ttm_sorted(dord, amts, end.toordinal())

    warm = _d(ddates[0]) + timedelta(days=372) if (skip_warmup and ddates) else None

    def point(i, end):
        if warm and end < warm:
            return None
        px = prices[i][1] * (rate(dates[i]) if rate else 1)
        t = ttm(end)
        return (end.isoformat() if freq == "month" else dates[i], round(t / px * 100, 3)) if px > 0 and t > 1e-9 else None

    out = []
    if freq in ("week", "day"):
        start = date(last.year - years, last.month, 1)
        if freq == "day":
            picks = [i for i, ds in enumerate(dates) if _d(ds) >= start]
        else:
            last_of_week = {}
            for i, ds in enumerate(dates):
                d = _d(ds)
                if d >= start:
                    last_of_week[d.isocalendar()[:2]] = i          # 同じ週は、あとの日付で上書き(週の最後の営業日が残る)
            picks = list(last_of_week.values())
        for i in picks:
            p = point(i, _d(dates[i]))
            if p:
                out.append(p)
        return out
    y, m = last.year - years, last.month
    while (y, m) <= (last.year, last.month):
        ny, nm = (y + (m == 12), m % 12 + 1)
        end = min(date(ny, nm, 1) - timedelta(days=1), last)
        i = bisect_right(dates, end.isoformat()) - 1
        if i >= 0:
            p = point(i, end)
            if p:
                out.append(p)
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


FINANCIAL_SECTORS = ("銀行業", "保険業", "証券、商品先物取引業", "その他金融業")   # 自己資本比率の見方が違うので、対象外にする


def equity_ratio(balance, sector):
    """直近の決算の自己資本比率(%)。総資産・自己資本が取れない、または金融業なら None。"""
    if sector in FINANCIAL_SECTORS:
        return None
    for b in reversed(balance or []):
        eq, assets = b.get("equity"), b.get("assets")
        if eq is not None and assets and assets > 0:
            return round(eq / assets * 100, 1)
    return None


def roa(raw):
    """直近の決算の ROA(総資産利益率, %) = 純利益 ÷ 期末の総資産。取れなければ None。金融業も、同じ式で出す(水準が低いので、見比べは同業種で)。"""
    from .trends import _near, _pct     # 循環 import を避けるため、ここで読む
    bal = raw.get("balance") or []
    for f in sorted((f for f in raw.get("financials") or [] if f.get("period_end")), key=lambda f: f["period_end"], reverse=True):
        b = _near(bal, f["period_end"])
        v = _pct(f.get("net_income"), (b or {}).get("assets"))
        if v is not None:
            return v
    return None


DEBT_FREE, NET_DEBT_FREE, HAS_DEBT = "無借金", "実質無借金", "有借金"


def debt_status(balance, sector):
    """直近の決算の、借金の状態: (判定, 有利子負債, 現金等)。判定は「無借金」(有利子負債がゼロ)・「実質無借金」(現金等 ≧ 有利子負債)・「有借金」。
    有利子負債(Yahooの Total Debt)が取れない、または金融業(預金・保険契約なども負債に入るため)は、(None, None, None)。"""
    if sector in FINANCIAL_SECTORS:
        return None, None, None
    for b in sorted(balance or [], key=lambda b: b.get("period_end") or "", reverse=True):
        debt, cash = b.get("debt"), b.get("cash")
        if debt is None:
            continue
        if debt <= 0:
            return DEBT_FREE, 0.0, cash
        return (NET_DEBT_FREE if cash is not None and cash >= debt else HAS_DEBT), debt, cash
    return None, None, None


# 配当方針の種類(tickers.json の policy_type)。画面の絞り込み(src/lib/policy.ts)と、同じ並びにすること
POLICY_TYPES = ("累進配当", "安定配当", "配当性向目標", "DOE目標", "業績連動", "その他", "未確認")


def policy_fields(raw) -> dict:
    """tickers.json の、配当方針の種類・目標・出典・確認日を、そのまま渡す(種類が決まった名前のときだけ。ない項目は出さない)。"""
    t = raw.get("policy_type")
    if t not in POLICY_TYPES:
        return {}
    got = {"policy_type": t, "policy_target": raw.get("policy_target"), "policy_source": raw.get("policy_source"),
           "policy_checked": raw.get("policy_checked")}
    return {k: v for k, v in got.items() if v}


def eps_growth(financials, min_periods=3):
    """EPS(1株利益)の年平均成長率(%)と、使った期の数。最初と最後が、どちらも黒字(EPS>0)で、3期以上のときだけ。概算。"""
    eps = [(r["year"], r["eps"]) for r in financials if r.get("eps") is not None]
    if len(eps) < min_periods:
        return None, None
    (y0, e0), (y1, e1) = eps[0], eps[-1]
    if e0 <= 0 or e1 <= 0 or y1 <= y0:
        return None, len(eps)
    return round(((e1 / e0) ** (1 / (y1 - y0)) - 1) * 100, 1), len(eps)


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


FCF_COVER_YEARS = 4   # 配当を、複数年のフリーCFで賄えているかを見る期間(取れる決算の上限は4〜5期)
FCF_COVER_MIN_YEARS = 3


def fcf_coverage_multi(cashflow, years=FCF_COVER_YEARS):
    """直近の決算数期の、フリーCFの合計 ÷ 配当に払った金額の合計。単年の波(設備投資の多い年など)に引きずられない。

    フリーCFは、Yahooの値を優先し、なければ 営業CF + 設備投資(負の値)。配当は、キャッシュフロー計算書の「支払った配当」。
    両方がそろった決算期が3期未満なら None(単年の値に頼る)。
    返すのは {ratio, years, negative_years(フリーCFがマイナスだった期の数), from, to}。"""
    rows = []
    for r in sorted(cashflow or [], key=lambda r: r.get("period_end") or ""):
        fcf = r.get("fcf")
        if fcf is None and r.get("op_cf") is not None and r.get("capex") is not None:
            fcf = r["op_cf"] + r["capex"]
        div = r.get("div_paid")
        if fcf is not None and div and div > 0:
            rows.append((r["period_end"], fcf, div))
    rows = rows[-years:]
    if len(rows) < FCF_COVER_MIN_YEARS:
        return None
    tot_div = sum(d for _, _, d in rows)
    return {"ratio": round(sum(f for _, f, _ in rows) / tot_div, 2), "years": len(rows),
            "negative_years": sum(1 for _, f, _ in rows if f < 0), "from": rows[0][0], "to": rows[-1][0]}


def fcf_coverage(fcf, ttm_dividend, shares):
    """フリーCF ÷ 配当総額。配当総額 = 1株配当 × 発行済株式数。算出できなければ None。"""
    if fcf is None or not shares or not ttm_dividend:
        return None
    total = ttm_dividend * shares
    return round(fcf / total, 2) if total > 0 else None


MIN_BUY_LINE_POINTS = 24   # 買い時ラインの算出に必要な月数(2年分)
BUY_LINE_QUANTILE = 0.80   # 過去の利回りの上位20%(=80パーセンタイル)


def quantile(values, q):
    """線形補間の分位点。values が空なら None。"""
    if not values:
        return None
    v = sorted(values)
    pos = q * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def buy_line(yield_values, ttm_dividend, price, min_points=None):
    """買い時の目安: (買い時利回り%, 買い時株価, 買い時まで下がる必要のある率%)。

    買い時利回り = その銘柄の過去10年(履歴が短ければ取得できた期間)の月末利回りの上位20%ライン(80パーセンタイル)。
    買い時株価   = 直近12ヶ月の配当 ÷ 買い時利回り(配当が変わらない前提)。
    買い時まで   = (現在株価 ÷ 買い時株価 − 1)を「下がる必要がある率」にしたもの。0以下なら既に買い時圏。
    履歴が短い(24ヶ月未満)場合や配当がない場合は (None, None, None)。
    """
    if len(yield_values) < (min_points or MIN_BUY_LINE_POINTS) or not ttm_dividend or not price:
        return None, None, None
    y = quantile(yield_values, BUY_LINE_QUANTILE)
    if not y or y <= 0:
        return None, None, None
    target = ttm_dividend / (y / 100)
    return round(y, 3), round(target, 1), round((1 - target / price) * 100, 1)


def price_on(prices, day):
    """指定日(YYYY-MM-DD)以前で最も新しい株価。なければ None。"""
    i = bisect_right([p[0] for p in prices], day) - 1
    return prices[i][1] if i >= 0 else None


def with_eps(financials, balance, max_gap_days=60):
    """EPS が取れない期は、純利益 ÷ 発行済み株式数(決算期末が近い貸借対照表の値)で補う。

    yfinance の「希薄化後EPS」は、日本株では、ほぼ取れない。EPSを使う PERの自己履歴比・EPSの成長率が、動かなくなるため。
    株式数は、その時点の値(分割で調整されていない)なので、分割をまたぐ期のEPSは、ずれることがある。概算。
    """
    bs = [(b["period_end"], b["shares"]) for b in (balance or []) if b.get("shares")]
    out = []
    for f in financials or []:
        eps, ni, end = f.get("eps"), f.get("net_income"), f.get("period_end")
        calc = False          # 純利益÷株式数で補った期か(詳細の決算表で、印を付けるため)
        if eps is None and ni is not None and end and bs:
            d = _d(end)
            gap, sh = min(((abs((_d(e) - d).days), s) for e, s in bs), key=lambda x: x[0])
            if gap <= max_gap_days:
                eps = ni / sh
                calc = True
        out.append({**f, "eps": eps, **({"eps_calc": True} if calc else {})})
    return out


def per_history(prices, financials):
    """決算期末時点の PER(期末株価 ÷ その期のEPS)のリスト。EPSが正の期だけ。yfinanceで取れる直近4〜5期が上限。"""
    out = []
    for f in financials:
        eps, end = f.get("eps"), f.get("period_end")
        px = price_on(prices, end) if end else None
        if px and eps and eps > 0:
            out.append(px / eps)
    return out


def pbr_history(prices, balance):
    """決算期末時点の PBR(期末株価 ÷ 1株当たり純資産)のリスト。"""
    out = []
    for b in balance:
        eq, sh, end = b.get("equity"), b.get("shares"), b.get("period_end")
        px = price_on(prices, end) if end else None
        if px and eq and sh and eq > 0 and sh > 0:
            out.append(px / (eq / sh))
    return out


MIN_HIST_POINTS = 3   # 自己履歴比を出すのに必要な過去の点数


def vs_history(current, hist, min_points=MIN_HIST_POINTS):
    """(現在値 ÷ 過去の中央値, 過去の中央値, 点数)。点数が足りなければ (None, None, 点数)。"""
    if not current or current <= 0 or len(hist) < min_points:
        return None, None, len(hist)
    med = quantile(hist, 0.5)
    return (round(current / med, 3), round(med, 2), len(hist)) if med else (None, None, len(hist))


def deviation_score(values, x, min_points=24):
    """偏差値(50 + 10 × (x − 平均) ÷ 標準偏差)。点数が足りない、またはばらつきがなければ None。

    利回りでは高いほど過去より割安寄り(50=平均、60=平均より1標準偏差高い)。分布の偏りは考慮しない目安。
    """
    if x is None or len(values) < min_points:
        return None
    mean = sum(values) / len(values)
    sd = (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5
    return round(50 + 10 * (x - mean) / sd, 1) if sd > 0 else None


def window_percentile(values, months, cur, min_points=24):
    """直近 months ヶ月分の月末利回りの中での位置(0〜100)。点数が足りなければ None。"""
    w = values[-months:]
    return percentile(w, cur) if cur is not None and len(w) >= min_points else None


def price_position(prices, days=252 * 10):
    """直近10年の終値の中での現在株価の位置(0=最安, 100=最高)。"""
    closes = [p[1] for p in prices[-days:]]
    return percentile(closes, closes[-1]) if len(closes) >= 250 else None


def drawdown_from_high(prices, days=252 * 3):
    """直近3年の高値からの下落率(%、0以下)。"""
    closes = [p[1] for p in prices[-days:]]
    return round((closes[-1] / max(closes) - 1) * 100, 1) if len(closes) >= 120 else None


def sma(prices, n):
    if len(prices) < n:
        return None
    return sum(p[1] for p in prices[-n:]) / n


def is_quality(nocut, inc, warnings, cfg=None, payout=None, roe=None, market_cap=None, turnover=None, yield_pct=None):
    """優良銘柄か。非減配と連続増配が基準以上で、買い時スコアの警告(赤字・100%超の配当性向など)がなく、
    利回りが下限(%)以上、配当性向が上限以下、ROEが下限以上、時価総額と1日の平均売買代金(円)が下限以上であること。
    利回り・配当性向・ROE・時価総額・売買代金が取れない銘柄は、その条件では除かない。"""
    c = quality_criteria(cfg)
    return (nocut >= c["min_nocut_years"] and inc >= c["min_increase_years"] and not warnings
            and (yield_pct is None or yield_pct >= c["min_yield"])
            and (payout is None or payout <= c["max_payout"])
            and (roe is None or roe >= c["min_roe"])
            and (market_cap is None or market_cap >= c["min_market_cap_oku"] * 1e8)
            and (turnover is None or turnover >= c["min_turnover_man"] * 1e4))


def profile_fields(p):
    """事業の説明(英語)・英語の業種名・サイト・従業員数。古い取得済みデータには無いので、無ければ None。"""
    p = p or {}
    biz = (p.get("business") or "").strip() or None
    emp = p.get("employees")
    return {"business": biz, "industry_en": (p.get("industry") or "").strip() or None,
            "website": (p.get("website") or "").strip() or None,
            "employees": int(emp) if isinstance(emp, (int, float)) and emp > 0 else None}


def change_info(cur, prev):
    """前年同期との比較。両方プラスなら増減率(%)。基準がゼロ以下だと率が極端になるので、区分(黒字転換など)で返す"""
    if cur is None or prev is None:
        return None
    if cur > 0 and prev > 0:
        return {"cur": cur, "prev": prev, "pct": round((cur / prev - 1) * 100, 1), "kind": "pct"}
    kind = "黒字転換" if prev <= 0 < cur else "赤字転落" if cur <= 0 < prev else "赤字継続"
    return {"cur": cur, "prev": prev, "pct": None, "kind": kind}


def quarter_yoy(quarters, price_date):
    """最新の四半期を、1年前の同じ四半期と比べる。1年前が見つからなければ None。
    最新の四半期が株価の日付から150日以上前なら stale(決算の反映が遅れている)"""
    qs = sorted((q for q in quarters or [] if q.get("period_end")), key=lambda q: q["period_end"])
    if not qs:
        return None
    last = qs[-1]
    y, mo = int(last["period_end"][:4]), last["period_end"][5:7]
    prev = next((q for q in qs if q["period_end"][:4] == str(y - 1) and q["period_end"][5:7] == mo), None)
    if prev is None:
        return None
    stale = False
    if price_date:
        stale = (date.fromisoformat(price_date) - date.fromisoformat(last["period_end"])).days > 150
    items = {k: change_info(last.get(k), prev.get(k)) for k in ("revenue", "op_income", "net_income")}
    return {"period_end": last["period_end"], "prev_end": prev["period_end"], "stale": stale, "items": items}


def latest_period_end(rows):
    """決算・四半期などの行のうち、いちばん新しい period_end(YYYY-MM-DD)。1つもなければ None"""
    return max((r["period_end"] for r in rows or [] if r.get("period_end")), default=None)


def _valuation_vs_self(m, raw, prices, fin_eps):
    """PER・PBR を、その銘柄自身の過去(決算期末)と比べる。取れる決算が4〜5期のため概算

    読む: m["per"], m["pbr"](build の基本の指標)。作る: per_vs_self / per_median / per_hist_n と、pbr の同じ3つ。"""
    ph, bh = per_history(prices, fin_eps), pbr_history(prices, raw.get("balance", []))
    m["per_vs_self"], m["per_median"], m["per_hist_n"] = vs_history(m["per"], ph)
    m["pbr_vs_self"], m["pbr_median"], m["pbr_hist_n"] = vs_history(m["pbr"], bh)


def _price_stats(m, raw, prices, px, today):
    """株価から計算する指標(位置・下落率・RSI・200日線乖離・52週の高安・1年の変化)を、m に入れる

    作る: price_pos / drawdown_3y / rsi14 / ma200_dev / high52 / low52 / pos52 / w52_* / beta / price_chg_1y。
    後ろの _dividend_context が、drawdown_3y と price_chg_1y を使うので、この関数を先に呼ぶこと。"""
    fu = raw["fundamentals"]
    m["price_pos"] = price_position(prices)
    m["drawdown_3y"] = drawdown_from_high(prices)
    m["rsi14"] = rsi(prices)
    ma = sma(prices, 200)
    if ma and px:
        m["ma200_dev"] = round((px / ma - 1) * 100, 2)
    if prices:
        yr = [p[1] for p in prices[-250:]]
        m["high52"], m["low52"] = max(yr), min(yr)
        if px and m["high52"] > m["low52"]:
            m["pos52"] = round((px - m["low52"]) / (m["high52"] - m["low52"]) * 100, 1)
    # 52週の高値・安値(Yahoo の値=日中)と、いまの株価の位置。表示だけ。採点の pos52 は終値ベースで別
    hi, lo = fu.get("w52_high"), fu.get("w52_low")
    m["w52_high"], m["w52_low"], m["beta"] = hi, lo, fu.get("beta")
    m["w52_pos"] = round((px - lo) / (hi - lo) * 100, 1) if px and hi and lo is not None and hi > lo else None
    m["w52_from_high"] = round((px / hi - 1) * 100, 1) if px and hi else None
    m["price_chg_1y"] = price_change_1y(prices, today)


FORECAST_SPLIT_RATIO = 2.5   # 会社予想が、前期・直近12か月の配当の、これ以上の倍率なら、基準のずれ(株式分割など)を疑って使わない


def regular_base(annual, last, est):
    """会社予想と比べる、前期(last)の配当。前期だけが、前の期からも今期の予想からも25%以上多いときは、特別配当・記念配当の上乗せと見て、
    その前の期の額を使う(元に戻るだけの銘柄を、減配と言わないため。dividends.find_skips と同じ考え方)。"""
    cur, prev = annual.get(last), annual.get(last - 1)
    if not cur:
        return None
    k = dividend_calc.SPIKE_RATIO
    return prev if prev and cur >= prev * k and cur >= est * k else cur


def _tanshin(rec, forecast, annual, ttm):
    """決算短信の内訳(breakdown.py)と会社予想(forecast.py)を、1株の基準がずれていないか確かめて、そろえる。(内訳 or None, {決算期: 会社予想})"""
    plan = dict(forecast or {})
    if not rec:
        return None, plan
    key, seen = str(rec["fy"]), annual.get(rec["fy"] - 1)
    if rec.get("annual") is None and rec.get("split"):      # 株式分割の途中で、年間の予想がない(中間は分割前、期末は分割後の額)。足した値を使わない
        plan.pop(key, None)
    elif key in plan:
        if plan[key].get("t", "") > rec["t"]:               # 会社予想のほうが新しい短信
            rec = {**rec, "annual": plan[key]["annual"]}
    prev = rec.get("prev")
    if prev and seen and not 0.7 <= seen / prev <= 1.43 and not rec.get("split"):
        return None, plan                                   # 短信のあとに株式分割があった。短信の額は、分割前の基準
    if rec.get("annual") is not None and key not in plan and ttm and 0.4 <= rec["annual"] / ttm <= 1.8:
        plan[key] = {k: rec.get(k) for k in ("annual", "t", "doc")}      # 予想の記録がない銘柄は、内訳と一緒に読んだ会社予想を使う
    return rec, plan


def reg_doc(rec):
    """続く配当の根拠にした決算短信。{t: 発表日, url: PDF(XBRL から読んだときは null), plan: 今期の予想, extra: [[決算期, 特別・記念の合計], ...]}"""
    return {"t": rec["t"], "url": rec.get("url"), "plan": rec.get("annual"),
            "extra": [[y, x] for y in (rec["fy"] - 1, rec["fy"]) if (x := dividend_calc.total_extra(rec, y))]}


def _ordinary_base(m, rec, est):
    """決算短信の内訳で、特別配当・記念配当を分ける。m["fwd_extra"] = 今期の予想に入っている分。m["fy_base"](予想と比べる前期の配当)を、推定から、前期の普通配当に置き換える。
    前期の配当が、短信と Yahoo で違うとき(株式分割で基準が違うなど)は、置き換えない"""
    m["fwd_extra"] = None
    if not rec or not est or rec.get("fy") != est["fy"]:
        return
    before = dividend_calc.total_extra(rec, est["fy"] - 1)
    if m["est_src"] == "company":
        m["fwd_extra"] = dividend_calc.total_extra(rec, est["fy"]) or None
    prev = rec.get("prev")
    if prev and m["fy_dividend"] and abs(m["fy_dividend"] / prev - 1) <= 0.02 and (before or rec.get("full")):
        m["fy_base"] = round(prev - before, 2) or None
    elif prev is None and m["fy_dividend"] and list((rec.get("extra") or {}).get(str(est["fy"] - 1)) or {}) == ["q4"]:
        # 期の途中で株式分割があり、短信に年間の合計がない。期末の額は分割後なので、Yahoo の年間(分割後)から、そのまま引ける
        m["fy_base"] = round(m["fy_dividend"] - before, 2) if m["fy_dividend"] > before else m["fy_base"]


def _fiscal_view(m, annual, check, divs, today, fy, px, forecast=None):
    """決算期ベースの配当と利回り(直近12か月の利回りとは別に、前期の通期実績と、今期の見込みを出す)。

    前期実績 = 直近の確定した決算期(今期のひとつ前)の年間配当。配当を出さなかった期は、実績なし。
    今期の見込み = 会社予想があれば、その年間配当(決算短信から。pipeline/forecast.py)。なければ、今期の確定分 + 前年同時期の残り(dividends.fiscal_estimate。推定)。
    会社予想が、すでに確定した分より少ないとき(予想が古い・特別配当)は、確定した分を下限にする。
    作るキー: fy_year, fy_dividend, fy_yield, est_dividend, est_yield, est_src("company" か "estimate")。内訳(est。詳細用)を返す。
    prior_irregular: 前の期が、特別配当・回数の増加と見られる期(連続増配の数えから飛ばした期)だと、見込みが多めになりうる。"""
    est = dividend_calc.fiscal_estimate(divs, today, fy)
    prior = annual.get(est["fy"] - 1) if est else None
    m["fy_year"] = est["fy"] - 1 if prior else None
    m["fy_dividend"] = round(prior, 2) if prior else None
    m["fy_yield"] = round(prior / px * 100, 3) if prior and px else None
    fc = (forecast or {}).get(str(est["fy"])) if est else None
    if est:
        est["source"] = "estimate"
        if fc and fc.get("annual") is not None:     # 会社予想(決算短信)があれば、それを使う
            ref = max(prior or 0, m.get("ttm_dividend") or 0)
            if ref and fc["annual"] >= FORECAST_SPLIT_RATIO * ref:
                # 前期・直近12か月の、どちらの2.5倍以上: 株式分割などで基準がずれている疑い(分割のあった年度は、中間の実績が分割前、
                # 期末の予想が分割後の基準で、足すと混ざる。Yahoo の配当は分割後に直してある)。使わず、推定のままにする
                est["forecast_rejected"] = {"annual": fc["annual"], "t": fc.get("t")}
            else:
                est["source"] = "company"
                est["forecast"] = {k: fc.get(k) for k in ("annual", "interim", "year_end", "t", "doc")}
                est["est"] = round(max(fc["annual"], est["confirmed"]), 4)
    m["est_src"] = est["source"] if est else None
    m["est_dividend"] = round(est["est"], 2) if est else None
    m["est_yield"] = round(est["est"] / px * 100, 3) if est and px else None
    m["fy_base"] = round(b, 2) if est and (b := regular_base(annual, est["fy"] - 1, est["est"])) else None   # 会社予想と比べる前期の配当(特別配当らしい上乗せは除く)
    if est:
        est["prior_irregular"] = est["fy"] - 1 in {s["year"] for s in check.get("skipped") or []}
    return est


def _financial_stats(m, raw, ttm, fin_eps, divs):
    """決算・貸借対照表・キャッシュフローから計算する指標と、データの基準日を、m に入れる

    読む: m["fcf"], m["price_date"](build の基本の指標)。
    作る: fcf_coverage / fcf_cover_multi / quarter_yoy / earnings_stable / latest_loss / equity_ratio / roa / debt_status / debt_amt / cash_amt / is_financial /
    financial_end / quarter_end / dividend_last / eps_cagr / eps_years。"""
    m["fcf_coverage"] = fcf_coverage(m["fcf"], ttm, raw["fundamentals"].get("shares"))
    m["fcf_cover_multi"] = fcf_coverage_multi(raw.get("cashflow"))
    m["quarter_yoy"] = quarter_yoy(raw.get("quarterly"), m["price_date"])
    m["earnings_stable"], m["latest_loss"] = earnings_flags(raw.get("financials", []))
    m["equity_ratio"] = equity_ratio(raw.get("balance"), raw.get("sector"))
    m["roa"] = roa(raw)
    m["debt_status"], m["debt_amt"], m["cash_amt"] = debt_status(raw.get("balance"), raw.get("sector"))
    m["is_financial"] = raw.get("sector") in FINANCIAL_SECTORS    # 金融業は、財務の指標(自己資本比率など)が、対象外
    # データの基準日: 財務(最新の決算期末)・四半期(最新の四半期末)・配当(最後の権利落ち日)。株価の基準日は price_date
    m["financial_end"] = latest_period_end(raw.get("financials"))
    m["quarter_end"] = latest_period_end(raw.get("quarterly"))
    m["dividend_last"] = max((d[0] for d in divs), default=None)    # divs は (権利落ち日, 1株配当) の並び
    m["eps_cagr"], m["eps_years"] = eps_growth(fin_eps)


def _dividend_context(m, annual):
    """配当の変化と、利回りが高く見える理由(増配・急落)を、m に入れる

    読む: m["price_chg_1y"], m["drawdown_3y"](_price_stats が作る)。作る: div_chg_fy / yield_cause / drop_weak。"""
    m["div_chg_fy"] = dividend_change_fy(annual)
    m["yield_cause"] = yield_cause(m["div_chg_fy"], m["price_chg_1y"], m["drawdown_3y"])
    m["drop_weak"] = drop_has_weakness(m) if m["yield_cause"] in ("drop", "both") else None


def build(raw, today=None, quality=None):
    """raw -> 画面用データ。quality は優良銘柄の基準(screening.json の quality 節)。
    指標(metrics)は、利回り・配当の基本 → _valuation_vs_self → _price_stats → _financial_stats → _dividend_context の順に作り、最後に判定(buy_signal)を付ける。
    順序には依存がある(_dividend_context は _price_stats の結果を使う)。各関数の docstring に、読むキーと作るキーを書いてある。"""
    today = today or date.today()
    prices, divs = raw["prices"], raw["dividends"]
    px = prices[-1][1] if prices else None
    ttm = ttm_at(divs, today)
    fy = fiscal_month(raw.get("financials"))
    dv = dividend_calc.analyze(divs, today, fy, history_truncated(divs, prices), OVERRIDES.get(raw.get("code")))
    annual, inc, nocut = dv["annual"], dv["inc"], dv["nocut"]
    yh = yield_history(prices, divs)
    yv = [v for _, v in yh]
    cur_yield = round(ttm / px * 100, 3) if px and ttm else None
    m = {
        "price": px,
        "price_date": prices[-1][0] if prices else None,   # 株価の時点(最終取引日)
        "yield": cur_yield,
        "ttm_dividend": round(ttm, 2),
        "div_cal": div_cal(divs, today),   # 直近12か月の配当の、権利落ち月ごとの額(保有の配当カレンダー用)
        "yield_avg": round(sum(yv) / len(yv), 3) if yv else None,
        "yield_years": min(YIELD_YEARS, round(len(yv) / 12, 1)) if yv else None,   # 平均・パーセンタイル・買い時ラインの実際の対象年数
        "yield_percentile": percentile(yv, cur_yield) if cur_yield is not None else None,
        # 現在の利回りが、過去(最大10年)の月末利回りの平均から標準偏差いくつ分離れているかを偏差値で(表示用。採点には使わない)
        "yield_dev": deviation_score(yv, cur_yield),
        # 利回りの位置を3年・5年でも見る(期間の取り方による偏りを減らす)
        "yield_pct_3y": window_percentile(yv, 36, cur_yield),
        "yield_pct_5y": window_percentile(yv, 60, cur_yield),
        "increase_years": inc,
        "nocut_years": nocut,
        "ma200_dev": None,
        "dividend_cagr": dividend_cagr(annual),
        "annual_years": len(annual),
        "fy_month": fy,   # 決算期の末月。年別配当・連続増配・非減配は、この決算期ごとに数える
        **{k: raw["fundamentals"].get(k) for k in ("per", "pbr", "roe", "payout", "eps", "op_margin",
                                                   "revenue_growth", "earnings_growth", "market_cap",
                                                   "debt_to_equity", "current_ratio", "fcf")},
        "volatility": volatility(prices),
        "avg_turnover": raw.get("avg_turnover"),
        "per_vs_sector": None,
        "pbr_vs_sector": None,
    }
    rec, plan = _tanshin(raw.get("div_breakdown"), raw.get("div_forecast"), annual, ttm)
    est = _fiscal_view(m, annual, dv["check"], divs, today, fy, px, plan)
    _ordinary_base(m, rec, est)
    extras = build_extras(raw, today, px, ttm)
    # 一度きりの配当(特別配当など)が混ざっているときは、続くとみられる額で、いまの利回り・過去との比較・目安株価を出す。直近12か月そのままの利回りは yield_ttm に残す
    m["yield_ttm"] = cur_yield
    m["reg_dividend"], m["reg_src"] = dividend_calc.regular(annual, ttm, m["est_dividend"] if m["est_src"] == "company" else extras["fwd_dps"], m["div_cal"], fy, rec, est and est["fy"])
    if m["reg_src"] in ("special", "count", "lower"):
        m["reg_doc"] = reg_doc(rec)
    if m["reg_dividend"] and px:
        cur_yield = round(m["reg_dividend"] / px * 100, 3)
        m.update({"yield": cur_yield, "yield_percentile": percentile(yv, cur_yield), "yield_dev": deviation_score(yv, cur_yield),
                  "yield_pct_3y": window_percentile(yv, 36, cur_yield), "yield_pct_5y": window_percentile(yv, 60, cur_yield)})
    m["buy_yield"], m["buy_price"], m["to_buy_pct"] = buy_line(yv, m["reg_dividend"] or ttm, px)
    fin_eps = with_eps(raw.get("financials", []), raw.get("balance", []))
    _valuation_vs_self(m, raw, prices, fin_eps)
    _price_stats(m, raw, prices, px, today)
    _financial_stats(m, raw, ttm, fin_eps, divs)
    _dividend_context(m, annual)
    # 予想の配当・利回りは、一覧でも使う(実績と切り替えて表示する)ので、一覧用の指標にも入れる。詳細の「予想の配当利回り」と同じ値
    m["fwd_dps"], m["fwd_yield"], m["fwd_warn"] = extras["fwd_dps"], extras["fwd_yield"], extras["fwd_warn"]
    m["cash_div_cover"] = extras["cash_div_cover"]    # 営業CF ÷ 配当の支払額(買い時の点数「営業CFの配当カバー」が使う)
    trends = build_trends(raw, prices, annual)
    # 指標に残す: 業種内の相対評価(relative.annotate)が、判定をもう一度計算するときも、この警告を含めるため(消すと、警告と、優良の判定が食い違う)
    m["risk_warnings"] = risk_warnings(m, trends)    # 配当が続かなくなりそうな兆し(警告になる。pipeline/risk.py)
    cr = cut_risk(m, raw.get("policy_type"))           # 減配リスク(低・中・高)。「高」は、買い時の点数に上限を掛ける(scoring.buy_signal)
    signal = buy_signal(m, cr["level"])
    # 価格推移は週次に間引いて軽量化
    cutoff = (today - timedelta(days=365 * PRICE_CHART_YEARS)).isoformat()
    recent = [p for p in prices if p[0] >= cutoff]
    price_hist = weekly(recent)
    # テクニカル指標(移動平均線からの乖離・MACD)。参考の表示とライブ検証の記録用で、判定・点数には使わない。
    technical, tech_flat = build_technical(prices, [p[0] for p in price_hist], px)
    m.update({"ma25_dev": None, "ma75_dev": None, "macd_pct": None, "macd_hist_pct": None, "macd_cross": None, **tech_flat})
    size, size_basis = resolve_size(raw.get("size"), m.get("market_cap"))
    more = build_more(raw)
    return {
        "code": raw["code"], "name": raw["name"], "sector": raw.get("sector"),
        "size": size, "size_basis": size_basis,                       # 大型/中型/小型 とその根拠(TOPIX or 時価総額)
        "style": style_for(raw.get("sector"), raw.get("style")),      # ディフェンシブ/景気敏感/中間(業種+個別上書き)
        "market": raw.get("market"),                                   # プライム/スタンダード/グロース(JPXの一覧から。ない銘柄は None)
        "earnings_date": extras["next_earnings"],                      # 次の決算発表の予定日(過去の日付は None)
        "ex_div_date": extras["ex_div_date"],                          # 次の権利落ち日(一覧の「権利付き最終日」の列用。過去の日付は None)
        "quality": is_quality(nocut, inc, signal["warnings"], quality, m.get("payout"), m.get("roe"),
                              m.get("market_cap"), raw.get("avg_turnover"), m.get("yield")),
        "policy": raw.get("policy", ""), **policy_fields(raw), "metrics": m,
        "watch": bool(raw.get("watch")),
        **profile_fields(raw.get("profile")),
        "extras": extras,
        "earnings": earnings.evaluate(raw.get("earnings")),
        "checklist": build_checklist(raw, m),
        "data_quality": data_quality(m, annual, dv["check"], more, today, raw.get("div_fixes")),   # データの質(取れていない項目・ずれ・特別配当の影響・古さ)。判定には使わない
        "cut_risk": cr,   # 減配リスク(低・中・高)と、その理由。点数には入れない(「高」のときだけ、買い時にしない)
        "signal": signal,
        "annual_dividends": [{"year": y, "dividend": v} for y, v in annual.items()],
        "dividend_check": dv["check"],
        "dividend_est": est,   # 今期の配当の見込みの内訳(確定分・前年同時期の残り)。推定で、会社の予想ではない
        "yield_history": yh, "price_history": price_hist,
        "board": board.series(prices),     # 一覧の「チャート」表示(日足・週足・月足)。書き出しで、別のファイルに分ける
        "technical": technical,   # 移動平均線からの乖離・MACD・トレンドの並び(詳細の「テクニカル」)。判定には使わない
        "trends": trends,   # 決算期ごとの推移(詳細の「財務の推移」のグラフ用)
        "more": more,   # ほかの指標(Yahooの値のうち、画面・採点に使っていなかったもの)。判定には使わない
        "financials": [{k: v for k, v in f.items() if k != "period_end"} for f in fin_eps],   # EPSは、補った値(取れない期は 純利益÷株式数)
        "quarters": (raw.get("quarterly") or [])[-5:],
        "updated": today.isoformat(),
    }
