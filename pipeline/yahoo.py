"""Yahoo Finance(yfinance)から1銘柄分の生データを取得する。"""
import time

import yfinance as yf


def pct(v):
    return None if v is None else round(v * 100, 2)


class NoDataError(Exception):
    """株価がまったく取れない(上場廃止・コード変更・Yahoo側の欠落)。再試行しても同じなので、失敗として扱う。"""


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
            fin.append({"year": col.year, "period_end": col.strftime("%Y-%m-%d"), "revenue": g("Total Revenue"),
                        "op_income": g("Operating Income"), "net_income": g("Net Income"),
                        "eps": g("Diluted EPS")})
        fin.sort(key=lambda r: r["year"])
    except Exception as e:
        print(f"  financials skipped: {e}")
    balance = []
    try:
        bs = t.balance_sheet
        pick = lambda col, keys: next((float(bs.at[k, col]) for k in keys
                                       if k in bs.index and bs.at[k, col] == bs.at[k, col]), None)
        for col in bs.columns:
            balance.append({"period_end": col.strftime("%Y-%m-%d"),
                            "equity": pick(col, ("Stockholders Equity", "Common Stock Equity")),
                            "shares": pick(col, ("Ordinary Shares Number", "Share Issued")),
                            "assets": pick(col, ("Total Assets",))})   # 自己資本比率(=自己資本÷総資産)の計算用
        balance.sort(key=lambda r: r["period_end"])
    except Exception as e:
        print(f"  balance sheet skipped: {e}")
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
        },
        "financials": fin, "balance": balance,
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
