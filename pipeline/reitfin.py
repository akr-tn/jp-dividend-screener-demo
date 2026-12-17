"""J-REITの決算の数字(貸借対照表・損益・キャッシュフロー)から、財務の指標を近似で計算する。

取れるもの(Yahoo の決算データ。J-REITは、直近4〜5期)から、次の4つを出す。REITが公表する正式な値(LTV・FFO)とは、別物の近似。
  - ltv         : 有利子負債 ÷ 総資産(%)。簿価ベース。REITが公表するLTV(鑑定評価額ベースなど)とは別
  - equity_ratio: 自己資本比率(%)
  - ffo         : FFOの近似(円) = 純利益 + 減価償却費。物件の売却損益は、除いていない
  - payout_ffo  : 分配金の支払い ÷ FFOの近似(%)。100%に近いほど、分配金に余力がない
  - ocf_cover   : 営業キャッシュフロー ÷ 分配金の支払い(倍)
NAV倍率・稼働率・正式なLTVは、Yahooにないので、出さない。
"""

# Yahooの決算の表から残す項目(表の名前: 項目名)
FIN_ROWS = {
    "bs": ("Total Assets", "Total Debt", "Stockholders Equity"),
    "is": ("Net Income", "Reconciled Depreciation"),
    "cf": ("Operating Cash Flow", "Free Cash Flow", "Depreciation And Amortization", "Cash Dividends Paid"),
}
FIN_PERIODS = 4     # 残す期の数(新しい順)


def _num(v):
    return float(v) if isinstance(v, (int, float)) and v == v else None


def extract(df, names, periods=FIN_PERIODS):
    """決算の表(行=項目、列=決算日。新しい順)から、項目ごとに [[決算日, 値]] を取り出す。表がなければ空。"""
    out = {}
    if df is None or getattr(df, "empty", True):
        return out
    for n in names:
        if n in df.index:
            out[n] = [[str(c)[:10], _num(v)] for c, v in list(df.loc[n].items())[:periods]]
    return out


def fetch_fin(t):
    """1銘柄分の決算の数字(ネットワーク。yfinance の Ticker を受け取る)。取れない表は、空にして続ける。"""
    out = {}
    for key, getter in (("bs", lambda: t.balance_sheet), ("is", lambda: t.financials), ("cf", lambda: t.cashflow)):
        try:
            out[key] = extract(getter(), FIN_ROWS[key])
        except Exception as e:
            print(f"  {key} skipped: {e}")
            out[key] = {}
    return out


def _by_date(table, name):
    return {d: v for d, v in (table or {}).get(name, []) if v is not None}


def _pct(a, b):
    return None if a is None or not b else round(a / b * 100, 1)


def build_history(fin):
    """決算の期ごとに、指標を計算する(新しい順)。何も計算できない期は、入れない。決算日は、表をまたいで、同じ日のものを使う。"""
    fin = fin or {}
    bs, inc, cf = fin.get("bs") or {}, fin.get("is") or {}, fin.get("cf") or {}
    ta, td, eq = (_by_date(bs, n) for n in ("Total Assets", "Total Debt", "Stockholders Equity"))
    ni, dep_is = _by_date(inc, "Net Income"), _by_date(inc, "Reconciled Depreciation")
    ocf, fcf, dep_cf, div = (_by_date(cf, n) for n in ("Operating Cash Flow", "Free Cash Flow", "Depreciation And Amortization", "Cash Dividends Paid"))
    dates = sorted(set(ta) | set(td) | set(ni) | set(ocf) | set(div), reverse=True)
    out = []
    for d in dates[:FIN_PERIODS]:
        dep = dep_cf.get(d, dep_is.get(d))
        ffo = ni[d] + dep if d in ni and dep is not None else None
        paid = abs(div[d]) if d in div else None
        row = {
            "period": d,
            "ltv": _pct(td.get(d), ta.get(d)),
            "equity_ratio": _pct(eq.get(d), ta.get(d)),
            "ffo": None if ffo is None else round(ffo),
            "payout_ffo": _pct(paid, ffo) if ffo and ffo > 0 else None,
            "ocf": None if d not in ocf else round(ocf[d]),
            "fcf": None if d not in fcf else round(fcf[d]),
            "ocf_cover": None if d not in ocf or not paid else round(ocf[d] / paid, 2),
        }
        if any(v is not None for k, v in row.items() if k != "period"):
            out.append(row)
    return out


def latest(history):
    """最新の期の指標(一覧に出すもの)。履歴がなければ、すべて None。"""
    h = history[0] if history else {}
    return {"fin_period": h.get("period"), "ltv": h.get("ltv"), "equity_ratio": h.get("equity_ratio"), "ffo": h.get("ffo"),
            "payout_ffo": h.get("payout_ffo"), "ocf_cover": h.get("ocf_cover")}
