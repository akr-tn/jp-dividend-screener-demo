"""Yahoo Finance(yfinance)から1銘柄分の生データを取得する。"""
import time
from datetime import datetime, timedelta, timezone

import yfinance as yf

JST = timezone(timedelta(hours=9))


def pct(v):
    return None if v is None else round(v * 100, 2)


def iso_date(ts):
    """Yahoo の UNIX 秒 → 日本時間の日付(YYYY-MM-DD)。"""
    try:
        return datetime.fromtimestamp(float(ts), JST).date().isoformat() if ts else None
    except (TypeError, ValueError, OSError):
        return None


class NoDataError(Exception):
    """株価がまったく取れない(上場廃止・コード変更・Yahoo側の欠落)。再試行しても同じなので、失敗として扱う。"""


def first_value(df, col, keys):
    """決算表(df)の1つの列(col)から、keys の順に探して、最初に取れた値を返す。なければ None。
    日本株は、項目名が株ごとに違うことがあるので、候補を並べる(例: 売上高は、Total Revenue がなく Operating Revenue だけのことが多い)。"""
    for k in keys:
        if k in df.index and df.at[k, col] == df.at[k, col]:
            return float(df.at[k, col])
    return None


def calendar_earnings(t):
    """Ticker.calendar の「Earnings Date」(日付のリスト)から、今日以降で最も近い日(YYYY-MM-DD)。取れなければ None。失敗しても、他のデータは止めない。"""
    try:
        cal = t.calendar
        days = cal.get("Earnings Date") if isinstance(cal, dict) else None
        today = datetime.now(timezone.utc).date()
        future = sorted(d for d in (days or []) if hasattr(d, "year") and hasattr(d, "isoformat") and d >= today)
        return future[0].isoformat() if future else None
    except Exception as e:
        print(f"  calendar skipped: {e}")
        return None


def fetch(code, policy, name=None, sector=None, size=None, style=None):
    t = yf.Ticker(f"{code}.T")
    # 配当調整なしの実株価。利回り推移(10年)に、TTM配当を出すための1年分を足して11年取る
    hist = t.history(period="11y", auto_adjust=False)
    prices = [(i.strftime("%Y-%m-%d"), round(float(c), 2)) for i, c in hist["Close"].dropna().items()]
    if not prices:
        raise NoDataError(f"{code}: 株価が取得できません(上場廃止・コード変更の可能性)")
    divs = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in t.dividends.items() if v > 0]
    # 直近60営業日の平均売買代金(円)=流動性の指標
    recent = hist[["Close", "Volume"]].dropna().tail(60)
    avg_turnover = float((recent["Close"] * recent["Volume"]).mean()) if len(recent) else None
    info = t.info or {}
    fin = []
    try:
        df = t.financials
        for col in df.columns:
            g = lambda k: (None if k not in df.index or df.at[k, col] != df.at[k, col] else float(df.at[k, col]))
            fin.append({"year": col.year, "period_end": col.strftime("%Y-%m-%d"), "revenue": first_value(df, col, ("Total Revenue", "Operating Revenue")),
                        "op_income": g("Operating Income"), "net_income": g("Net Income"),
                        "eps": g("Diluted EPS")})
        fin.sort(key=lambda r: r["year"])
    except Exception as e:
        print(f"  financials skipped: {e}")
    # 四半期の損益(画面に出すだけで、採点には使わない)。1銘柄あたり、リクエストが1つ増える
    quarterly = []
    try:
        qd = t.quarterly_income_stmt
        for col in qd.columns:
            quarterly.append({"period_end": col.strftime("%Y-%m-%d"),
                              "revenue": first_value(qd, col, ("Total Revenue", "Operating Revenue")),
                              "op_income": first_value(qd, col, ("Operating Income",)),
                              "net_income": first_value(qd, col, ("Net Income",))})
        quarterly.sort(key=lambda r: r["period_end"])
    except Exception as e:
        print(f"  quarterly skipped: {e}")
    balance = []
    try:
        bs = t.balance_sheet
        pick = lambda col, keys: next((float(bs.at[k, col]) for k in keys
                                       if k in bs.index and bs.at[k, col] == bs.at[k, col]), None)
        for col in bs.columns:
            balance.append({"period_end": col.strftime("%Y-%m-%d"),
                            "equity": pick(col, ("Stockholders Equity", "Common Stock Equity")),
                            "shares": pick(col, ("Ordinary Shares Number", "Share Issued")),
                            "assets": pick(col, ("Total Assets",)),   # 自己資本比率(=自己資本÷総資産)の計算用
                            # ウォッチ銘柄のチェックリスト用(配当の継続力・現金等の割合)
                            "retained": pick(col, ("Retained Earnings",)),
                            "cash": pick(col, ("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents")),
                            "cur_assets": pick(col, ("Current Assets",)),
                            "liabilities": pick(col, ("Total Liabilities Net Minority Interest",)),
                            "invest": pick(col, ("Investmentin Financial Assets", "Available For Sale Securities", "Long Term Equity Investment"))})
        balance.sort(key=lambda r: r["period_end"])
    except Exception as e:
        print(f"  balance sheet skipped: {e}")
    cashflow = []
    try:
        cf = t.cashflow
        g = lambda col, k: (None if k not in cf.index or cf.at[k, col] != cf.at[k, col] else float(cf.at[k, col]))
        for col in cf.columns:
            div, iss = g(col, "Cash Dividends Paid"), g(col, "Net Common Stock Issuance")
            cashflow.append({"period_end": col.strftime("%Y-%m-%d"), "op_cf": g(col, "Operating Cash Flow"),
                             "div_paid": None if div is None else abs(div),               # 支払いは負の値で返るので、正にそろえる
                             "buyback": None if iss is None else max(0.0, -iss),          # 株式の純発行がマイナス=自社株買い
                             "capex": g(col, "Capital Expenditure")})
        cashflow.sort(key=lambda r: r["period_end"])
    except Exception as e:
        print(f"  cashflow skipped: {e}")
    return {
        "code": code, "name": name or info.get("longName") or info.get("shortName") or code,
        "sector": sector or info.get("sector"), "size": size, "style": style, "policy": policy, "prices": prices, "dividends": divs,
        "avg_turnover": avg_turnover,
        # 事業の説明(英語)。Yahoo は日本語の説明を返さない。取得済みの info から取るだけで、追加のリクエストは無い
        "profile": {"business": info.get("longBusinessSummary"), "industry": info.get("industry"),
                    "website": info.get("website"), "employees": info.get("fullTimeEmployees")},
        "fundamentals": {
            "per": info.get("trailingPE"), "pbr": info.get("priceToBook"),
            "roe": pct(info.get("returnOnEquity")), "payout": pct(info.get("payoutRatio")),
            "eps": info.get("trailingEps"), "op_margin": pct(info.get("operatingMargins")),
            "revenue_growth": pct(info.get("revenueGrowth")),
            "earnings_growth": pct(info.get("earningsGrowth")), "market_cap": info.get("marketCap"),
            # 財務健全性・キャッシュの裏付け(金融業は None になりやすく、その場合は採点対象外)
            "debt_to_equity": info.get("debtToEquity"), "current_ratio": info.get("currentRatio"),
            "fcf": info.get("freeCashflow"), "shares": info.get("sharesOutstanding"),
            # 参考情報(採点には使わない)
            "fwd_per": info.get("forwardPE"), "fwd_eps": info.get("epsForward"),
            "yield5y_avg": info.get("fiveYearAvgDividendYield"),     # Yahoo が計算した5年平均の配当利回り(%)
            "ex_div_date": iso_date(info.get("exDividendDate")),
            # 次の決算発表の予定日。カレンダー(Yahooの予定。会社の発表前は、前年からの推定を含む)を優先し、なければ info から
            "earnings_date": calendar_earnings(t) or iso_date(info.get("earningsTimestampStart") or info.get("earningsTimestamp")),
            "inst_pct": pct(info.get("heldPercentInstitutions")),
            "target_mean": info.get("targetMeanPrice"), "target_n": info.get("numberOfAnalystOpinions"),
            "rec_key": info.get("recommendationKey"),
            # 52週の高値・安値(日中の値)とベータ。表示だけで、採点には使わない。取得済みの info から取るだけ
            "w52_high": info.get("fiftyTwoWeekHigh"), "w52_low": info.get("fiftyTwoWeekLow"), "beta": info.get("beta"),
        },
        "financials": fin, "balance": balance, "cashflow": cashflow, "quarterly": quarterly,
    }


def fetch_retry(code, policy, name, sector, size=None, style=None, tries=3):
    for n in range(tries):
        try:
            return fetch(code, policy, name, sector, size, style)
        except NoDataError:
            raise     # 再試行しない
        except Exception as e:
            print(f"  retry {code} ({n + 1}/{tries}): {e}")
            time.sleep(5 * (n + 1))
    raise RuntimeError(f"{code}: gave up")
