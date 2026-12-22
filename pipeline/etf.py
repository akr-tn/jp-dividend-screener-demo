"""米国ETFのデータ取得・計算。etfs.json のETFを、Yahoo Finance(yfinance)から取り、public/data/etfs.json に出力する。

株(日本株)とは別のデータ・別の画面。ETFには決算(PER・ROE・配当性向など)がないので、総合スコアや優良の判定は付けない。
株価・分配金の履歴から、利回り・利回りの推移と過去比較・分配の成長・トータルリターンを計算し、
経費率・純資産・組入上位・業種の比率などの基本情報をそのまま載せる。
実行: python -m pipeline.etf(取得して出力)/ python -m pipeline.etf --sample(合成サンプル)
"""
import bisect
import math
import random
import statistics
import sys
import time
from datetime import date, timedelta

from . import config, parallel, rawcache
from .technical import build_technical
from .metrics import (PRICE_CHART_YEARS, YIELD_YEARS, annual_dividends, buy_line, deviation_score, drawdown_from_high,
                      price_on, price_position, streaks, ttm_at, volatility, weekly, yield_history, _d, div_cal)

ADJ_YEARS = 6          # トータルリターン(最長5年)に使う、配当込みの株価の期間
YIELD_MIN_POINTS = {"day": 504, "week": 104, "month": 24}   # 利回りの推移で、平均・偏差値・目安を出すのに必要な点数(どれも、約2年分)
DESC_MAX = 700         # 説明文(英語)の最大文字数

# Yahoo の業種の名前(funds_data.sector_weightings のキー) → 日本語
SECTOR_JA = {"realestate": "不動産", "consumer_cyclical": "一般消費財", "basic_materials": "素材", "consumer_defensive": "生活必需品",
             "technology": "情報技術", "communication_services": "通信サービス", "financial_services": "金融", "utilities": "公益事業",
             "industrials": "資本財", "energy": "エネルギー", "healthcare": "ヘルスケア"}


def is_stock(meta) -> bool:
    return (meta or {}).get("kind") == "stock"


def _num(v):
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


INFO_KEYS = ("longName", "shortName", "category", "fundFamily", "legalType", "currency", "totalAssets", "navPrice", "yield",
             "netExpenseRatio", "annualReportExpenseRatio", "beta3Year", "fundInceptionDate", "ytdReturn")
# 米国の個別株(etfs.json で kind が "stock" のもの)。ETFと同じ取り方で、会社の指標(PER・PBR・ROE・配当性向など)も、infoから取る
STOCK_INFO_KEYS = INFO_KEYS + ("sector", "industry", "marketCap", "trailingPE", "priceToBook", "returnOnEquity", "payoutRatio",
                               "trailingEps", "dividendRate", "fiveYearAvgDividendYield", "longBusinessSummary")
# Yahoo の個別株の業種(sector。英語) → 日本語
STOCK_SECTOR_JA = {"Technology": "情報技術", "Healthcare": "ヘルスケア", "Financial Services": "金融", "Consumer Defensive": "生活必需品",
                   "Consumer Cyclical": "一般消費財", "Energy": "エネルギー", "Utilities": "公益事業", "Industrials": "資本財・サービス",
                   "Basic Materials": "素材", "Communication Services": "通信サービス", "Real Estate": "不動産"}



def fetch(symbol, meta, info_keys=INFO_KEYS, with_fund=True, fin=None):
    """1銘柄分の生データを取得する(ネットワーク)。株価が取れなければ例外。
    info_keys: Yahooの info から残す項目。with_fund: 組入・業種などの、ファンドの情報(funds_data)も取るか(J-REITは取らない)。
    fin: 決算の数字を取る関数(yfinance の Ticker を受け取り、dict を返す。J-REITが使う)。失敗しても、株価の取得は止めない。"""
    import yfinance as yf
    t = yf.Ticker(symbol)
    hist = t.history(period="11y", auto_adjust=False)
    close = hist["Close"].dropna()
    prices = [(i.strftime("%Y-%m-%d"), round(float(c), 3)) for i, c in close.items()]
    if not prices:
        raise RuntimeError(f"{symbol}: 株価が取得できません")
    adj_all = hist["Adj Close"].dropna() if "Adj Close" in hist else close
    cut = (date.today() - timedelta(days=ADJ_YEARS * 366)).isoformat()
    adj = [(i.strftime("%Y-%m-%d"), round(float(c), 4)) for i, c in adj_all.items() if i.strftime("%Y-%m-%d") >= cut]
    divs = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in t.dividends.items() if v > 0]
    recent = hist[["Close", "Volume"]].dropna().tail(60)
    avg_turnover = float((recent["Close"] * recent["Volume"]).mean()) if len(recent) else None
    info = {}
    try:
        info = t.info or {}
    except Exception as e:
        print(f"  info skipped: {e}")
    fund = {"top": [], "sectors": {}, "stock_pct": None, "turnover_ratio": None, "description": None}
    try:
        if not with_fund:
            raise StopIteration
        fd = t.funds_data
        try:
            th = fd.top_holdings
            fund["top"] = [{"symbol": str(i), "name": str(r.get("Name") or ""), "pct": _num(r.get("Holding Percent"))}
                           for i, r in th.iterrows()][:10]
        except Exception as e:
            print(f"  top holdings skipped: {e}")
        try:
            fund["sectors"] = {k: _num(v) for k, v in (fd.sector_weightings or {}).items() if _num(v)}
        except Exception as e:
            print(f"  sectors skipped: {e}")
        try:
            fund["stock_pct"] = _num((fd.asset_classes or {}).get("stockPosition"))
        except Exception as e:
            print(f"  asset classes skipped: {e}")
        try:
            fund["description"] = fd.description
        except Exception:
            pass
        try:
            ops = fd.fund_operations
            fund["turnover_ratio"] = _num(ops.loc["Annual Holdings Turnover"].iloc[0])
        except Exception:
            pass
    except StopIteration:
        pass
    except Exception as e:
        print(f"  funds_data skipped: {e}")
    out = {"symbol": symbol, "meta": meta, "prices": prices, "adj": adj, "dividends": divs, "avg_turnover": avg_turnover,
           "info": {k: info.get(k) for k in info_keys}, "fund": fund}
    if fin is not None:
        try:
            out["fin"] = fin(t)
        except Exception as e:
            print(f"  fin skipped: {e}")
    return out


FX_CODE = "JPY=X"      # 円/ドルの為替(1ドルが何円か)。Yahooのコード


def _fetch_daily_close(code, digits, what):
    """Yahooの指数・為替の、日次の終値(11年分)を [(日付, 値)] で取得する(ネットワーク)。取れなければ例外。"""
    import yfinance as yf
    close = yf.Ticker(code).history(period="11y")["Close"].dropna()
    series = [(i.strftime("%Y-%m-%d"), round(float(c), digits)) for i, c in close.items() if c > 0]
    if not series:
        raise RuntimeError(f"{what}が取得できません")
    return series


def _retry(fetch_once, label, tries=3):
    """取得を、間をあけて数回やり直す。取れなければ None(呼ぶ側は、その欄だけなくして続ける)。"""
    for n in range(tries):
        try:
            return fetch_once()
        except Exception as e:
            print(f"  retry {label} ({n + 1}/{tries}): {e}")
            time.sleep(5 * (n + 1))
    return None


def fetch_fx():
    """円/ドルの日次の終値(11年分)。取れなければ例外。"""
    return _fetch_daily_close(FX_CODE, 3, "円/ドルの為替")


def fetch_fx_retry(tries=3):
    return _retry(fetch_fx, "fx", tries)


VIX_CODE = "^VIX"    # 米国株の恐怖指数(S&P500の、今後30日の変動の予想)。Yahooのコード


def fetch_vix():
    """VIX指数の日次の終値(11年分)。取れなければ例外。"""
    return _fetch_daily_close(VIX_CODE, 2, "VIX指数")


def fetch_vix_retry(tries=3):
    return _retry(fetch_vix, "vix", tries)


class Fx:
    """日付から、その日(なければ直前)の円/ドルを引く。"""

    def __init__(self, rates):
        self.rates = sorted((d, r) for d, r in rates)
        self.dates = [d for d, _ in self.rates]

    def at(self, ds):
        i = bisect.bisect_right(self.dates, ds) - 1
        return self.rates[max(i, 0)][1]      # それより前の日付は、いちばん古い値で代用する

    @property
    def last(self):
        return self.rates[-1]


def fx_summary(fx):
    """為替の水準: 最新の円/ドルが、取得できた期間(最大11年)の中で、どこにあるか。
    percentile = 期間中の日のうち、最新と同じかそれより円高だった日の割合(%)。100に近いほど、期間中でいちばん円安に近い。
    dev_pct = 期間の平均からの乖離(%。プラスが、円安)。chg_1y = 1年前からの変化(%。プラスが、円安)。chart = 週ごとの推移(5営業日ごと)。
    """
    rates = fx.rates
    cur_d, cur = rates[-1]
    vals = [r for _, r in rates]
    avg = sum(vals) / len(vals)
    ago_d = (_d(cur_d) - timedelta(days=365)).isoformat()
    chg_1y = round((cur / fx.at(ago_d) - 1) * 100, 1) if rates[0][0] <= (_d(ago_d) + timedelta(days=14)).isoformat() else None
    return {"years": round((_d(cur_d) - _d(rates[0][0])).days / 365.25, 1), "avg": round(avg, 2), "min": round(min(vals), 2), "max": round(max(vals), 2),
            "percentile": round(sum(1 for v in vals if v <= cur) / len(vals) * 100), "dev_pct": round((cur / avg - 1) * 100, 1), "chg_1y": chg_1y,
            "chart": [[ds, r] for ds, r in weekly(rates)]}


def fx_info(fx):
    """etfs.json の fx(最新のレートと、水準)。為替が取れていなければ None"""
    return {"pair": "USDJPY", "date": fx.last[0], "rate": fx.last[1], **fx_summary(fx)} if fx else None


def vix_info(series):
    """etfs.json の vix: 最新のVIXと、取得できた期間(最大11年)の中での水準。取れていなければ None。
    percentile = 期間中の日のうち、最新と同じかそれより低かった日の割合(%)。100に近いほど、期間中でいちばん高い(不安が強い)。
    chg_1y = 1年前の値からの差(ポイント。プラスが、不安が強まった)。chart = 週ごとの推移(5営業日ごと)。"""
    if not series:
        return None
    series = sorted(series)
    cur_d, cur = series[-1]
    vals = [v for _, v in series]
    ago_d = (_d(cur_d) - timedelta(days=365)).isoformat()
    ago = [v for ds, v in series if ds <= ago_d]
    chg_1y = round(cur - ago[-1], 1) if ago and series[0][0] <= (_d(ago_d) + timedelta(days=14)).isoformat() else None
    return {"code": VIX_CODE, "date": cur_d, "value": round(cur, 2), "years": round((_d(cur_d) - _d(series[0][0])).days / 365.25, 1),
            "avg": round(sum(vals) / len(vals), 1), "median": round(statistics.median(vals), 1), "min": round(min(vals), 1), "max": round(max(vals), 1),
            "percentile": round(sum(1 for v in vals if v <= cur) / len(vals) * 100), "chg_1y": chg_1y, "chart": [[ds, v] for ds, v in weekly(series)]}


def ret_parts(prices, adj, fx, today, years):
    """円建ての年率リターンを、株価・分配金・為替に分ける。(リターンは掛け算で重なるので、合計は、足し算とは少しずれる)
    price = ドル建ての株価の変化(分配金を除く)、dividend = 分配金を再投資した分、fx = 円/ドルの変化(プラスが円安)、total = 円建てのリターン。
    total_return(adj_jpy, ...) と同じ基準日を使うので、total は ret_Ny(円建て)と一致する。履歴が足りなければ None。
    """
    if not adj or not prices:
        return None
    at = (today - timedelta(days=int(365.25 * years))).isoformat()
    if adj[0][0] > (_d(at) + timedelta(days=14)).isoformat():
        return None
    i = max(bisect.bisect_right([p[0] for p in adj], at) - 1, 0)
    (bd, ba), (ed, ea) = adj[i], adj[-1]
    pb, pe = price_on(prices, bd), price_on(prices, ed)
    if not (ba and pb and pe and ba > 0 and pb > 0):
        return None
    usd, px, fxr = ea / ba, pe / pb, fx.at(ed) / fx.at(bd)
    ann = lambda r: round((r ** (1 / years) - 1) * 100, 1)
    return {"years": years, "price": ann(px), "dividend": ann(usd / px), "fx": ann(fxr), "total": ann(usd * fxr)}


def fetch_retry(symbol, meta, tries=3):
    opts = {"info_keys": STOCK_INFO_KEYS, "with_fund": False} if is_stock(meta) else {}      # 個別株は、ファンドの情報(組入・業種配分)が無い
    return parallel.with_retry(lambda: fetch(symbol, meta, **opts), symbol, tries)


# ---------- 計算 ----------

def full_year_dividends(divs, today):
    """暦年ごとの分配金の合計。終わっていない年と、運用の途中から始まった最初の年(分配の回数が少ない年)は除く。"""
    annual = annual_dividends(divs, today, 12)
    if len(annual) < 2:
        return annual
    cnt = {}
    for ds, _ in divs:
        y = _d(ds).year
        cnt[y] = cnt.get(y, 0) + 1
    ys = sorted(annual)
    rest = sorted(cnt[y] for y in ys[1:])
    typical = rest[len(rest) // 2]
    if cnt.get(ys[0], 0) < typical:     # 最初の年は、途中から分配が始まっただけ(増配に見えてしまう)
        annual.pop(ys[0])
    # 支払日のずれで、その年だけ回数が1回多い・少ない年は、1回あたりの額を、通常の回数に直して比べる
    # (直さないと、5回の年の翌年が、減配に見える。例: コカ・コーラ 2001年は5回、2002年は4回)
    if typical >= 2:
        for y in list(annual):
            if abs(cnt.get(y, 0) - typical) == 1 and cnt.get(y, 0) >= 1:
                annual[y] = annual[y] / cnt[y] * typical
    return annual


def cagr(annual, years):
    """直近の確定年を基準にした、分配の年平均成長率(%)。years年前の年が無い(または分配がゼロ)なら None。"""
    ys = sorted(annual)
    if not ys:
        return None
    last = ys[-1]
    base = last - years
    if base not in annual or annual[base] <= 0 or annual[last] <= 0:
        return None
    return round(((annual[last] / annual[base]) ** (1 / years) - 1) * 100, 2)


def total_return(adj, today, years):
    """配当込みの株価でみた、年率のリターン(%)。years=1 のときは、そのままの騰落率。履歴が足りなければ None。"""
    if not adj:
        return None
    at = (today - timedelta(days=int(365.25 * years))).isoformat()
    if adj[0][0] > (_d(at) + timedelta(days=14)).isoformat():
        return None
    base = price_on(adj, at) or adj[0][1]
    if not base or base <= 0:
        return None
    r = adj[-1][1] / base
    return round((r ** (1 / years) - 1) * 100, 1)


def price_return_1y(prices, today):
    at = (today - timedelta(days=365)).isoformat()
    if prices[0][0] > (_d(at) + timedelta(days=14)).isoformat():
        return None
    base = price_on(prices, at) or prices[0][1]
    return round((prices[-1][1] / base - 1) * 100, 1) if base else None


def max_drawdown(prices, days=252 * 5):
    """直近5年の、高値からの最大下落率(%、0以下)。"""
    px = [p[1] for p in prices[-days:]]
    if len(px) < 120:
        return None
    peak, worst = px[0], 0.0
    for v in px:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return round(worst * 100, 1)


def build(raw, today=None, fx=None, yield_freq="week"):
    """fx: Fx(円/ドル)。渡すと、円建ての株価の推移・分配金・リターンも作る(為替の変動を含む実績)。
    yield_freq: 利回りの推移の点の間隔。"week"=週ごと(米国ETF・米国株。初期値。10年で約520点)/ "month"=月末ごと(J-REIT。reit.py)/
    "day"=営業日ごと(約2,500点。1銘柄のファイルが約4倍になり、データ更新のたびに、リポジトリが増えるので、使っていない)。
    どの間隔でも、config.split_yield で、銘柄ごとのファイルに分けて出す。
    設立1年目(最初の配当から12か月)の点も含める(直近12か月の窓に配当が足りず、利回りが低く出るが、そのまま)。"""
    today = today or date.today()
    meta, info, fund = raw["meta"], raw.get("info") or {}, raw.get("fund") or {}
    prices, divs = [tuple(p) for p in raw["prices"]], [tuple(d) for d in raw["dividends"]]
    adj = [tuple(p) for p in raw.get("adj") or []]
    price = prices[-1][1]
    ttm = round(ttm_at(divs, _d(prices[-1][0])), 4)
    cur_yield = round(ttm / price * 100, 2) if price and ttm else None
    yh = yield_history(prices, divs, YIELD_YEARS, freq=yield_freq)       # 米国は週ごと(月末ごとでは粗いので)。平均・偏差値・目安も、この点から出す
    vals = [v for _, v in yh]
    min_pts = YIELD_MIN_POINTS[yield_freq]
    by, bp, to_buy = buy_line(vals, ttm, price, min_pts)
    annual = full_year_dividends(divs, today)
    inc, nocut = streaks(annual)
    last_two = sorted(annual)[-2:]
    div_chg = round((annual[last_two[1]] / annual[last_two[0]] - 1) * 100, 1) if len(last_two) == 2 and annual[last_two[0]] > 0 else None
    n12 = sum(1 for ds, _ in divs if _d(ds) > today - timedelta(days=365))
    er = info.get("netExpenseRatio")
    if er is None and info.get("annualReportExpenseRatio") is not None:
        er = _num(info["annualReportExpenseRatio"]) * 100
    ymap = info.get("yield")
    inception = info.get("fundInceptionDate")
    if isinstance(inception, (int, float)):
        inception = date.fromtimestamp(inception).isoformat()
    start = _d(prices[0][0])
    chart_from = (today - timedelta(days=int(PRICE_CHART_YEARS * 365.25))).isoformat()
    recent = [p for p in prices if p[0] >= chart_from]
    weekly_prices = weekly(recent)        # 5営業日ごと(株の画面と同じ)
    # テクニカル(移動平均線の乖離・MACD・RSI)。株の詳細と同じ。参考の表示で、判定には使わない
    technical = build_technical(prices, [d for d, _ in weekly_prices], price)[0]
    sectors = sorted(({"label": SECTOR_JA.get(k, k), "pct": round(v * 100, 1)} for k, v in (fund.get("sectors") or {}).items()),
                     key=lambda x: -x["pct"])
    desc = (fund.get("description") or info.get("longBusinessSummary") or "").strip()      # 個別株は、会社の説明(英語)
    jpy = None
    if fx:
        # 直近12か月の窓は、ドル建て(metrics.ttm_at)と同じ、最新の株価の日を基準にする。
        # today を基準にすると、株価の日と today が数日ずれるときに、その間に払われた分配が、円建てだけ抜ける(VYMなどで1回分が欠けた)
        at = _d(prices[-1][0])
        ttm_jpy = sum(v * fx.at(ds) for ds, v in divs if at - timedelta(days=365) < _d(ds) <= at)
        adj_jpy = [(ds, p * fx.at(ds)) for ds, p in adj]
        yen_px = [(ds, p * fx.at(ds)) for ds, p in prices]
        by_year = {}
        for ds, v in divs:
            by_year[_d(ds).year] = by_year.get(_d(ds).year, 0) + v * fx.at(ds)
        # 円建ての利回りの推移(月末。ドル建てと同じ期間・同じ月)。分配金は受け取った日の為替、株価は月末の為替で換算する。
        # 平均・偏差値・目安(買い時)の利回りも、円建ての履歴から出し直す(ドル建ての値を、そのまま使わない)
        yh_jpy = yield_history(prices, divs, YIELD_YEARS, rate=fx.at, freq=yield_freq)
        vals_jpy = [v for _, v in yh_jpy]
        price_jpy = price * fx.at(prices[-1][0])
        cur_jpy = round(ttm_jpy / price_jpy * 100, 2) if price_jpy and ttm_jpy else None
        by_jpy, bp_jpy, to_buy_jpy = buy_line(vals_jpy, ttm_jpy, price_jpy, min_pts)
        jpy = {
            "yield_history": yh_jpy,
            "yield_avg": round(sum(vals_jpy) / len(vals_jpy), 2) if vals_jpy else None,
            "yield_years": YIELD_YEARS if len(vals_jpy) >= min_pts else None,
            "yield_dev": deviation_score(vals_jpy, cur_jpy, min_pts),
            "buy_yield": by_jpy, "buy_price": bp_jpy, "to_buy_pct": to_buy_jpy,
            "ttm_dividend": round(ttm_jpy, 1) if ttm_jpy else None,
            "price_history": [[ds, round(p * fx.at(ds), 1)] for ds, p in weekly_prices],
            "annual_dividends": [{"year": y, "dividend": round(by_year.get(y, 0), 1)} for y in annual][-10:],
            "ret_1y": total_return(adj_jpy, today, 1), "ret_3y": total_return(adj_jpy, today, 3), "ret_5y": total_return(adj_jpy, today, 5),
            "ret_parts": [p for p in (ret_parts(prices, adj, fx, today, y) for y in (1, 3, 5)) if p],
            # 円建てのテクニカル(円に換算した日足から。為替の変動を含む)
            "technical": build_technical(yen_px, [d for d, _ in weekly_prices], yen_px[-1][1])[0] if yen_px else None,
        }
    return {
        "symbol": raw["symbol"], "name": meta.get("name") or info.get("longName") or raw["symbol"], "name_en": info.get("longName") or info.get("shortName"),
        "group": meta.get("group"), "kind": "stock" if is_stock(meta) else None, "category": info.get("category"), "family": info.get("fundFamily"), "currency": info.get("currency") or "USD",
        "inception": inception, "history_start": prices[0][0], "history_years": round((today - start).days / 365.25, 1),
        "description": desc[:DESC_MAX] + ("…" if len(desc) > DESC_MAX else "") if desc else None,
        "metrics": {
            "price": price, "price_date": prices[-1][0], "ttm_dividend": ttm or None, "div_cal": div_cal(divs, _d(prices[-1][0])), "yield": cur_yield,
            "yield_yahoo": None if ymap is None else round(_num(ymap) * 100, 2) if _num(ymap) is not None and _num(ymap) < 1 else _num(ymap),
            "yield_avg": round(sum(vals) / len(vals), 2) if vals else None, "yield_years": YIELD_YEARS if len(vals) >= min_pts else None,
            "yield_dev": deviation_score(vals, cur_yield, min_pts), "buy_yield": by, "buy_price": bp, "to_buy_pct": to_buy,
            "div_cagr_3y": cagr(annual, 3), "div_cagr_5y": cagr(annual, 5), "div_chg_last": div_chg,
            "increase_years": inc, "nocut_years": nocut, "payments_12m": n12,
            "ret_1y": total_return(adj, today, 1), "ret_3y": total_return(adj, today, 3), "ret_5y": total_return(adj, today, 5),
            "price_ret_1y": price_return_1y(prices, today), "volatility": volatility(prices),
            "drawdown_3y": drawdown_from_high(prices), "max_drawdown_5y": max_drawdown(prices), "price_pos": price_position(prices),
            "expense_ratio": None if er is None else round(_num(er), 3), "aum": _num(info.get("totalAssets")), "nav": _num(info.get("navPrice")),
            "avg_turnover": raw.get("avg_turnover"), "beta": _num(info.get("beta3Year")), "stock_pct": None if fund.get("stock_pct") is None else round(fund["stock_pct"] * 100, 1),
            "turnover_ratio": None if fund.get("turnover_ratio") is None else round(fund["turnover_ratio"] * 100, 0),
        },
        "yield_history": yh,
        "price_history": weekly_prices,
        "technical": technical,
        "annual_dividends": [{"year": y, "dividend": round(v, 3)} for y, v in annual.items()][-10:],
        "top_holdings": [{"symbol": h["symbol"], "name": h["name"], "pct": None if h["pct"] is None else round(h["pct"] * 100, 1)} for h in fund.get("top") or []],
        "sectors": sectors,
        "jpy": jpy,
        **(stock_fields(info) if is_stock(meta) else {}),
    }


def stock_fields(info: dict) -> dict:
    """個別株だけの項目: 業種(日本語)と、会社の指標(時価総額・PER・PBR・ROE・配当性向・EPS・Yahooの予想の年間配当)。取れないものは None。
    ROE・配当性向は、Yahooが割合(0.25)で返すので、%にする。配当性向がマイナス(赤字)や、極端に大きい値は、そのまま出す(画面で判断)"""
    def pct(v):
        n = _num(v)
        return None if n is None else round(n * 100, 1)

    def rnd(v, d):
        n = _num(v)
        return None if n is None else round(n, d)
    return {"sector": STOCK_SECTOR_JA.get(info.get("sector"), info.get("sector")), "industry_en": info.get("industry"),
            "company": {"market_cap": _num(info.get("marketCap")), "per": rnd(info.get("trailingPE"), 1), "pbr": rnd(info.get("priceToBook"), 2),
                        "roe": pct(info.get("returnOnEquity")), "payout": pct(info.get("payoutRatio")), "eps": rnd(info.get("trailingEps"), 2),
                        "fwd_dps": rnd(info.get("dividendRate"), 3), "yield5y_avg": rnd(info.get("fiveYearAvgDividendYield"), 2)}}


# ---------- 取得と出力 ----------

def refresh_raw(etfs):
    def one(e):
        print("fetch", e["symbol"])
        return {"tk": {"code": e["symbol"], **e}, "raw": fetch_retry(e["symbol"], e)}
    records, failed = [], []
    for e, (ok, v) in zip(etfs, parallel.map_ordered(one, etfs, "ETFs")):
        if ok:
            records.append(v)
        else:
            print("  FAILED", v)
            failed.append(e["symbol"])
    return records, failed


def reuse_raw(cache, etfs):
    """保存済みの生データを、今の etfs.json に合わせる。(records, 取得が必要な追加分)を返す。外されたETFは除く。"""
    by = {r["tk"]["code"]: r for r in cache["records"] if r["raw"].get("prices")}
    records, missing = [], []
    for e in etfs:
        r = by.get(e["symbol"])
        if r:
            records.append({"tk": {"code": e["symbol"], **e}, "raw": {**r["raw"], "meta": e}})   # 名前・グループは、今の etfs.json を使う
        else:
            missing.append(e)
    return records, missing


def run(refresh: bool, today=None):
    """ETFのデータを作って出力する。(取得した=キャッシュを保存すべき)かどうかを返す。失敗しても、株のデータには影響させない。"""
    cfg = config.load_etfs()
    etfs, groups = cfg["etfs"], cfg["groups"]
    cache = None if refresh else rawcache.load(config.ETF_RAW_PATH)
    fx_rates = None
    if cache is not None:
        fx_rates = next((r["raw"]["fx"] for r in cache["records"] if r["tk"]["code"] == FX_CODE and r["raw"].get("fx")), None)
    if cache is not None:
        records, missing = reuse_raw(cache, etfs)
        failed, fetched_on, changed = [c for c in dict.fromkeys(cache["failed"]) if any(e["symbol"] == c for e in etfs)], cache["fetched_on"], False
        missing = [e for e in missing if e["symbol"] not in failed]
        print(f"ETF REUSE: {len(records)} from raw cache of {fetched_on}" + (f", fetching {len(missing)} newly added" if missing else ""))
        if missing:
            added, new_failed = refresh_raw(missing)
            records += added
            failed = list(dict.fromkeys(failed + new_failed))
            changed = bool(added)
    else:
        if not refresh:
            print("ETF RAW CACHE MISS: full fetch")
        records, failed = refresh_raw(etfs)
        fetched_on, changed = date.today(), True
    if not records:
        print("ETF: no data fetched; keeping previous file")
        return False
    vix_series = None
    if cache is not None:
        vix_series = next((r["raw"]["vix"] for r in cache["records"] if r["tk"]["code"] == VIX_CODE and r["raw"].get("vix")), None)
    if vix_series is None:                     # VIXも同じ(取れなくても、ETFの出力は続け、VIXの欄だけなくす)
        vix_series = fetch_vix_retry()
        changed = changed or vix_series is not None
    if fx_rates is None:                       # 為替は、保存済みになければ取り直す(失敗しても、ETFの出力は続け、円の表示だけなくす)
        fx_rates = fetch_fx_retry()
        changed = changed or fx_rates is not None
    if changed:
        saved = records + ([{"tk": {"code": FX_CODE}, "raw": {"fx": fx_rates}}] if fx_rates else []) \
                        + ([{"tk": {"code": VIX_CODE}, "raw": {"vix": vix_series}}] if vix_series else [])
        rawcache.save(config.ETF_RAW_PATH, saved, failed, fetched_on)
    fx = Fx(fx_rates) if fx_rates else None
    order = {e["symbol"]: i for i, e in enumerate(etfs)}
    out = sorted((build(r["raw"], fetched_on, fx) for r in records), key=lambda x: order.get(x["symbol"], 999))
    config.write_etf_dataset(out, fetched_on, sample=False, failed=failed, groups=groups,
                             fx=fx_info(fx), vix=vix_info(vix_series))
    print(f"ETF ok {len(out)}, failed {failed}")
    return changed


# ---------- 合成サンプル(動作確認用) ----------

def gen(symbol, meta, today):
    rnd = random.Random(symbol)
    px, start = rnd.uniform(30, 160), today - timedelta(days=11 * 365)
    prices, adj, d, p = [], [], start, px
    while d <= today:
        if d.weekday() < 5:
            p *= math.exp(rnd.gauss(0.0003, 0.01))
            prices.append((d.isoformat(), round(p, 3)))
        d += timedelta(days=1)
    rate, grow = rnd.uniform(0.02, 0.08), rnd.choice([0.0, 0.02, 0.05, 0.08])
    divs, y = [], today.year - 11
    if meta.get("group") == "金(ゴールド)":      # 金の現物は、分配金を出さない
        y = today.year + 1
    amt = prices[0][1] * rate
    while y <= today.year:
        for mth in (3, 6, 9, 12):
            ds = date(y, mth, 20)
            if ds <= today:
                divs.append((ds.isoformat(), round(amt / 4, 3)))
        amt *= 1 + grow + rnd.uniform(-0.01, 0.02)
        y += 1
    cut = (today - timedelta(days=ADJ_YEARS * 366)).isoformat()
    adj = [(d_, round(v * (1 + 0.00015) ** i, 4)) for i, (d_, v) in enumerate(prices) if d_ >= cut]
    sectors = {k: rnd.random() for k in ("technology", "financial_services", "healthcare", "energy", "utilities", "consumer_defensive")}
    tot = sum(sectors.values())
    return {"symbol": symbol, "meta": meta, "prices": prices, "adj": adj, "dividends": divs, "avg_turnover": rnd.uniform(2e7, 4e9),
            "info": {"longName": f"{symbol} (synthetic sample)", "category": "Large Value", "fundFamily": "Sample", "currency": "USD",
                     "totalAssets": rnd.uniform(1e9, 1e11), "netExpenseRatio": round(rnd.uniform(0.03, 0.6), 2), "beta3Year": round(rnd.uniform(0.5, 1.1), 2),
                     "fundInceptionDate": int(rnd.uniform(1.2e9, 1.6e9)),
                     **({"sector": rnd.choice(list(STOCK_SECTOR_JA)), "industry": "Sample Industry", "marketCap": rnd.uniform(5e10, 3e12),
                         "trailingPE": round(rnd.uniform(9, 32), 1), "priceToBook": round(rnd.uniform(1, 9), 2), "returnOnEquity": round(rnd.uniform(0.05, 0.4), 3),
                         "payoutRatio": round(rnd.uniform(0.2, 0.8), 3), "trailingEps": round(rnd.uniform(2, 9), 2), "dividendRate": round(rate * px, 2),
                         "fiveYearAvgDividendYield": round(rnd.uniform(1.5, 4.5), 2),
                         "longBusinessSummary": "This is a synthetic sample company used only to check the screen."} if is_stock(meta) else {})},
            "fund": {"top": [{"symbol": s, "name": f"Sample Corp {s}", "pct": round(rnd.uniform(0.01, 0.06), 4)} for s in ("AAA", "BBB", "CCC", "DDD", "EEE")],
                     "sectors": {k: v / tot for k, v in sectors.items()}, "stock_pct": 0.99, "turnover_ratio": 0.2,
                     "description": "This is a synthetic sample fund used only to check the screen. It does not describe a real fund."}}


def main(mock=False):
    """合成のサンプルデータを出力する。mock=True は更新ジョブの動作確認用(画面に「モック」の帯を出す)。"""
    today = date.today()
    cfg = config.load_etfs()
    rnd, rate, rates, d = random.Random("fx"), 110.0, [], today - timedelta(days=11 * 365)
    while d <= today:                       # 合成の為替(110円→150円あたりを、ゆるく往復)
        if d.weekday() < 5:
            rate = min(160.0, max(95.0, rate * math.exp(rnd.gauss(0.0002, 0.004))))
            rates.append((d.isoformat(), round(rate, 3)))
        d += timedelta(days=1)
    fx = Fx(rates)
    vix, series, d = 18.0, [], today - timedelta(days=11 * 365)
    while d <= today:                       # 合成のVIX(14〜40のあたりを、ゆるく往復)
        if d.weekday() < 5:
            vix = min(60.0, max(10.0, vix * math.exp(rnd.gauss(0.0, 0.05) + 0.03 * (math.log(18.0) - math.log(vix)))))
            series.append((d.isoformat(), round(vix, 2)))
        d += timedelta(days=1)
    out = [build(gen(e["symbol"], e, today), today, fx) for e in cfg["etfs"]]
    config.write_etf_dataset(out, today, sample=True, failed=[], groups=cfg["groups"], mock=mock,
                             fx=fx_info(fx), vix=vix_info(series))
    print("etf sample", len(out))


if __name__ == "__main__":
    if "--sample" in sys.argv:
        main()
    else:
        run(refresh=True)
