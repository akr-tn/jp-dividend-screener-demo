"""Yahoo Finance(yfinance)から1銘柄分の生データを取得する。

取得は2種類ある。
  - 全部(fetch): 株価の履歴11年・配当・info・決算(年次・四半期)・貸借対照表・キャッシュフロー・決算日。1銘柄あたり、Yahooへの問い合わせが約8回。
  - 差分(light_update): 直近4か月の株価・配当と、info だけ(問い合わせは2回)。保存済みの生データに、足して合わせる。
    決算などは、年4回しか変わらないので、決算発表のあと(needs_full)と、週1回の全取得のときだけ、取り直す。
"""
import threading
import time
from datetime import date, datetime, timedelta, timezone

import yfinance as yf

from . import parallel
from .dividends import fix_split_day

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


def info_for_raw(info) -> dict:
    """info を、生データに、丸ごと残す(いま使っていない項目も、あとから分析できるように)。数値・文字・真偽・日付(UNIX秒)の
    1つの値だけ残す。事業の説明(長い文)は、profile に別に残しているので除く。リストや入れ子(役員など)は除く。"""
    out = {}
    for k, v in (info or {}).items():
        if k == "longBusinessSummary" or isinstance(v, (list, dict, tuple, set)):
            continue
        if isinstance(v, bool) or v is None or isinstance(v, str):
            out[k] = v[:200] if isinstance(v, str) else v
        elif isinstance(v, (int, float)) and v == v and v not in (float("inf"), float("-inf")):
            out[k] = v
    return out


def statement_all(df) -> dict:
    """決算表(損益・貸借対照表・キャッシュフロー)を、取れた行すべてのまま残す。{期末日: {項目: 値}}。値が無い(NaN)項目は除く。"""
    out = {}
    for col in df.columns:
        row = {}
        for k in df.index:
            try:
                v = float(df.at[k, col])
            except (TypeError, ValueError):
                continue
            if v == v and v not in (float("inf"), float("-inf")):
                row[str(k)] = v
        out[col.strftime("%Y-%m-%d")] = row
    return out


def info_ok(info) -> bool:
    """info が、取れているか。Yahooの認証(crumb)が無効になると、例外ではなく、空(または、中身のほとんどない)結果が返る。"""
    return bool(info) and bool(info.get("marketCap") or info.get("sharesOutstanding") or info.get("longBusinessSummary"))


_AUTH_LOCK = threading.Lock()
_AUTH_RESET_AT = [0.0]
AUTH_RESET_GAP = 20.0      # 認証のやり直しは、並列のワーカーが、一斉に、何度もやらないよう、この秒数に1回まで


def reset_auth(force: bool = False) -> bool:
    """Yahooの認証(cookie と crumb)を捨てて、次のリクエストで取り直させる。yfinance の内部(YfData)を使うので、
    なければ(バージョンが違えば)何もしない。やり直したら True。"""
    with _AUTH_LOCK:
        now = time.monotonic()
        if not force and now - _AUTH_RESET_AT[0] < AUTH_RESET_GAP:
            return False
        _AUTH_RESET_AT[0] = now
        try:
            d = yf.data.YfData()
            with d._cookie_lock:
                d._crumb = None
                d._cookie = None
                jar = getattr(getattr(d, "_session", None), "cookies", None)
                if jar is not None:
                    jar.clear()
            return True
        except Exception as e:
            print(f"  reset_auth skipped: {e}")
            return False


def get_info(t):
    """Ticker.info。取れなければ(例外・空)、認証をやり直して、取り直す(最大3回)。それでも取れなければ、取れたところまで({} のことも)。
    株価・決算は、info がなくても出せる。制限(429)のときは、例外のまま投げる(呼び出し側が、全体を止めて、取り直す)。"""
    info = {}
    for n in range(3):
        try:
            info = t.info or {}
            if info_ok(info):
                return info
            print(f"  info empty ({n + 1}/3)")        # 認証(crumb)が無効のときなど。yfinance は、例外にしない
            reset_auth()
        except Exception as e:
            if parallel.is_rate_limited(e):
                raise
            print(f"  info failed ({n + 1}/3): {e}")
            if "401" in str(e) or "Crumb" in str(e):
                reset_auth()
            elif n >= 1:
                break          # 認証のせいではない失敗(銘柄が見つからない、など)は、2回で、あきらめる
        time.sleep(2)
    return info


def info_missing(raw) -> bool:
    """保存する記録に、info 由来の値(時価総額)が入っていないか。"""
    return not ((raw or {}).get("fundamentals") or {}).get("market_cap")


def refill_info(raw):
    """info だけをもう一度取って、profile・fundamentals を埋め直した記録を返す(取れなければ、そのまま)。決算日は、元のまま。"""
    info = get_info(yf.Ticker(f"{raw['code']}.T"))
    if not info_ok(info):
        return raw
    return {**raw, "profile": profile_from_info(info), "info": info_for_raw(info),
            "fundamentals": fundamentals_from_info(info, (raw.get("fundamentals") or {}).get("earnings_date"))}


def profile_from_info(info):
    # 事業の説明(英語)。Yahoo は日本語の説明を返さない。取得済みの info から取るだけで、追加のリクエストは無い
    return {"business": info.get("longBusinessSummary"), "industry": info.get("industry"),
            "website": info.get("website"), "employees": info.get("fullTimeEmployees")}


def fundamentals_from_info(info, earnings_date):
    """info の値から、指標(PER・PBR・ROE・配当性向・時価総額など)を作る。earnings_date は、次の決算発表の予定日(別に取る)。"""
    return {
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
        "fwd_dps": info.get("dividendRate"),                     # Yahoo の予想の年間配当(1株・円)。会社の公式予想そのものではない。ETF・REITは空
        "ex_div_date": iso_date(info.get("exDividendDate")),
        # 次の決算発表の予定日。カレンダー(Yahooの予定。会社の発表前は、前年からの推定を含む)を優先し、なければ info から
        "earnings_date": earnings_date,
        "inst_pct": pct(info.get("heldPercentInstitutions")),
        "target_mean": info.get("targetMeanPrice"), "target_n": info.get("numberOfAnalystOpinions"),
        "rec_key": info.get("recommendationKey"),
        # 52週の高値・安値(日中の値)とベータ。表示だけで、採点には使わない。取得済みの info から取るだけ
        "w52_high": info.get("fiftyTwoWeekHigh"), "w52_low": info.get("fiftyTwoWeekLow"), "beta": info.get("beta"),
    }


def fetch(code, policy, name=None, sector=None, size=None, style=None):
    t = yf.Ticker(f"{code}.T")
    # 配当調整なしの実株価。利回り推移(10年)に、TTM配当を出すための1年分を足して11年取る
    hist = t.history(period="11y", auto_adjust=False)
    prices = [(i.strftime("%Y-%m-%d"), round(float(c), 2)) for i, c in hist["Close"].dropna().items()]
    if not prices:
        raise NoDataError(f"{code}: 株価が取得できません(上場廃止・コード変更の可能性)")
    divs = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in t.dividends.items() if v > 0]
    # 株式分割と同じ日の配当は、Yahooが分割後の額に直さないことがある(宝&CO: 中間配当90円が、分割前の額のまま)。ここで直し、直した記録を残す
    splits = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in hist["Stock Splits"].items() if v > 0] if "Stock Splits" in hist else []
    divs, div_fixes = fix_split_day(divs, splits)
    # 直近60営業日の平均売買代金(円)=流動性の指標
    recent = hist[["Close", "Volume"]].dropna().tail(60)
    avg_turnover = float((recent["Close"] * recent["Volume"]).mean()) if len(recent) else None
    info = get_info(t)
    statements = {}       # 決算表の全行(使っていない行も、あとから分析できるように残す。追加のリクエストは、ない)
    fin = []
    try:
        df = t.financials
        statements["income"] = statement_all(df)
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
        statements["quarterly_income"] = statement_all(qd)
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
        statements["balance"] = statement_all(bs)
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
                            "debt": pick(col, ("Total Debt",)),   # 有利子負債(借入金・社債。リース債務を含むことがある)。無借金の判定用
                            "invest": pick(col, ("Investmentin Financial Assets", "Available For Sale Securities", "Long Term Equity Investment"))})
        balance.sort(key=lambda r: r["period_end"])
    except Exception as e:
        print(f"  balance sheet skipped: {e}")
    cashflow = []
    try:
        cf = t.cashflow
        statements["cashflow"] = statement_all(cf)
        g = lambda col, k: (None if k not in cf.index or cf.at[k, col] != cf.at[k, col] else float(cf.at[k, col]))
        for col in cf.columns:
            div, iss = g(col, "Cash Dividends Paid"), g(col, "Net Common Stock Issuance")
            cashflow.append({"period_end": col.strftime("%Y-%m-%d"), "op_cf": g(col, "Operating Cash Flow"),
                             "div_paid": None if div is None else abs(div),               # 支払いは負の値で返るので、正にそろえる
                             "buyback": None if iss is None else max(0.0, -iss),          # 株式の純発行がマイナス=自社株買い
                             "capex": g(col, "Capital Expenditure"),
                             # 財務の推移のグラフ用(投資・財務のキャッシュフロー、フリーキャッシュフロー)
                             "inv_cf": g(col, "Investing Cash Flow"), "fin_cf": g(col, "Financing Cash Flow"),
                             "fcf": g(col, "Free Cash Flow")})
        cashflow.sort(key=lambda r: r["period_end"])
    except Exception as e:
        print(f"  cashflow skipped: {e}")
    return {
        "code": code, "name": name or info.get("longName") or info.get("shortName") or code,
        "sector": sector or info.get("sector"), "size": size, "style": style, "policy": policy, "prices": prices, "dividends": divs,
        "div_fixes": div_fixes,   # 分割と同じ日の配当を直した記録 [[日付, Yahooの値, 直した値, 分割の比率]]。なければ空
        "avg_turnover": avg_turnover,
        "profile": profile_from_info(info),
        "fundamentals": fundamentals_from_info(info, calendar_earnings(t) or iso_date(info.get("earningsTimestampStart") or info.get("earningsTimestamp"))),
        "full_on": date.today().isoformat(),   # 全部を取った日(決算などは、この日のもの)。差分の更新で、取り直すかどうかの判断に使う
        "financials": fin, "balance": balance, "cashflow": cashflow, "quarterly": quarterly,
        "info": info_for_raw(info), "statements": statements,      # Yahooの、取れた値の全部(画面・採点に使っていない項目を含む)
    }


def fetch_retry(code, policy, name, sector, size=None, style=None, tries=3):
    return parallel.with_retry(lambda: fetch(code, policy, name, sector, size, style), code, tries, fatal=(NoDataError,))


# ---------- 差分の更新(株価・配当・info だけ。決算などは、保存済みのものを使う) ----------

LIGHT_PERIOD = "4mo"          # 差分で取る株価の期間。直近60営業日の売買代金と、保存済みとの重なりの確認に足りる長さ
HISTORY_YEARS_DAYS = 11 * 365 + 3
OVERLAP_TOLERANCE = 0.005     # 保存済みと、同じ日の終値が、これ以上ずれたら、株式分割などで過去が書き換わったと見て、全部取り直す


class NeedFull(Exception):
    """差分では足りない(株式分割・保存済みのデータが古すぎる、など)。全部取り直す。"""


def fetch_light(code):
    """直近4か月の株価・配当(1回)と info(1回)だけを取る。"""
    t = yf.Ticker(f"{code}.T")
    hist = t.history(period=LIGHT_PERIOD, auto_adjust=False)     # 配当・株式分割の列も、一緒に返る
    prices = [(i.strftime("%Y-%m-%d"), round(float(c), 2)) for i, c in hist["Close"].dropna().items()]
    if not prices:
        raise NoDataError(f"{code}: 株価が取得できません(上場廃止・コード変更の可能性)")
    divs = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in hist["Dividends"].items() if v > 0] if "Dividends" in hist else []
    split = bool("Stock Splits" in hist and (hist["Stock Splits"].fillna(0) > 0).any())
    recent = hist[["Close", "Volume"]].dropna().tail(60)
    avg_turnover = float((recent["Close"] * recent["Volume"]).mean()) if len(recent) else None
    return {"prices": prices, "dividends": divs, "split": split, "avg_turnover": avg_turnover, "info": get_info(t)}


def merge_light(raw, light, today):
    """保存済みの生データ(raw)に、差分(light)を足して合わせる。新しい dict を返す(raw は変えない)。
    差分の期間の株価・配当は、Yahooの今の値で置き換える。株式分割・重なりがない・同じ日の終値が合わない、のときは NeedFull。"""
    if light["split"]:
        raise NeedFull("株式分割があります")
    old = dict(raw["prices"])
    tail = light["prices"]
    first, last_old = tail[0][0], raw["prices"][-1][0]
    common = [(d, c) for d, c in tail if d in old]
    if not common:
        raise NeedFull("保存済みの株価と、重なる日がありません(保存済みが古すぎます)")
    # 保存済みの、いちばん新しい日は、取得が場中だと途中の値のことがあるので、確かめない
    bad = [d for d, c in common if d != last_old and old[d] and abs(c / old[d] - 1) > OVERLAP_TOLERANCE]
    if bad:
        raise NeedFull(f"保存済みと終値が合いません({bad[0]} など。株式分割・修正の可能性)")
    cut = (today - timedelta(days=HISTORY_YEARS_DAYS)).isoformat()
    prices = [p for p in raw["prices"] if cut <= p[0] < first] + tail
    # 配当は、株価と違って、古い分も切らずに全部残す(連続増配・非減配の年数を、取得できる限り、長く数えるため。数が少ないので、重くならない)
    divs = [d for d in raw["dividends"] if d[0] < first] + light["dividends"]
    out = {**raw, "prices": prices, "dividends": divs, "avg_turnover": light["avg_turnover"] if light["avg_turnover"] is not None else raw.get("avg_turnover")}
    info = light["info"]
    if info:    # info が取れなかったときは、前回の値のまま
        out["profile"] = profile_from_info(info)
        out["info"] = info_for_raw(info)
        out["fundamentals"] = fundamentals_from_info(info, (raw.get("fundamentals") or {}).get("earnings_date"))   # 決算日は、全部取るときに更新する
    return out


def light_update(raw, today):
    """1銘柄の差分の更新(ネットワーク)。NeedFull なら、呼び出し側が、全部取り直す。"""
    light = parallel.with_retry(lambda: fetch_light(raw["code"]), raw["code"], fatal=(NoDataError,))
    return merge_light(raw, light, today)


def needs_full(raw, today):
    """差分ではなく、決算なども含めて取り直すか。全部を取った日(full_on)がない、または、決算発表の予定日を過ぎたのに、
    そのあと(発表の翌日以降)まだ全部を取り直していないとき。Yahooに決算が載るまで数日かかることがあるので、発表の2日後まで、毎日取り直す。"""
    full_on = raw.get("full_on")
    if not full_on:
        return True
    ed = (raw.get("fundamentals") or {}).get("earnings_date")
    if not ed:
        return False
    ed_d, fo = date.fromisoformat(ed), date.fromisoformat(full_on)
    return today > ed_d and fo < ed_d + timedelta(days=2)
