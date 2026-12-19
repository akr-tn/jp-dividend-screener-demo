"""決算期ごとの推移(詳細画面の「財務の推移」のグラフ用)。

損益(売上・営業利益・純利益・EPS)、貸借対照表(自己資本・総資産)、キャッシュフロー(営業・投資・財務・フリー)、
配当(1株配当)から、決算期ごとの1行にまとめる。値は、決算期ごとの、そのままの値と、そこから計算した比率(%)。
Yahoo で取れるのは、直近4〜5期だけ(長くは遡れない)。取れない値は None(グラフでは、その年を飛ばす)。
"""
from datetime import date

PERIOD_MATCH_DAYS = 45   # 損益と貸借対照表・キャッシュフローで、決算期末の日付が、少しずれることがある


def _gap(a, b):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _near(rows, end):
    """決算期末が、最も近い行(PERIOD_MATCH_DAYS 以内)。なければ None"""
    best = min((r for r in rows if r.get("period_end")), key=lambda r: _gap(r["period_end"], end), default=None)
    return best if best is not None and _gap(best["period_end"], end) <= PERIOD_MATCH_DAYS else None


def _pct(num, den, digits=1):
    return round(num / den * 100, digits) if num is not None and den and den > 0 else None


def _growth(cur, prev):
    """前の期より何%増えたか。前の期が0以下のときは、比べられないので None"""
    return round((cur / prev - 1) * 100, 1) if cur is not None and prev is not None and prev > 0 else None


def _price_on(prices, day):
    from .metrics import price_on
    return price_on(prices, day)


def build_trends(raw, prices, annual):
    """決算期の古い順の行のリスト。損益(financials)の決算期を軸にし、なければ、キャッシュフローの決算期を軸にする"""
    from .metrics import with_eps
    fin = with_eps([f for f in raw.get("financials") or [] if f.get("period_end")], raw.get("balance") or [])
    bal, cfs = raw.get("balance") or [], raw.get("cashflow") or []
    axis = fin or [{"period_end": c["period_end"], "year": int(c["period_end"][:4])} for c in cfs if c.get("period_end")]
    rows, prev = [], None
    for f in sorted(axis, key=lambda r: r["period_end"]):
        end = f["period_end"]
        b, c = _near(bal, end), _near(cfs, end)
        rev, op, ni, eps = f.get("revenue"), f.get("op_income"), f.get("net_income"), f.get("eps")
        eq, assets, sh = (b or {}).get("equity"), (b or {}).get("assets"), (b or {}).get("shares")
        px = _price_on(prices, end)
        dps = annual.get(f.get("year"))
        op_cf, capex = (c or {}).get("op_cf"), (c or {}).get("capex")
        fcf = (c or {}).get("fcf")
        if fcf is None and op_cf is not None and capex is not None:
            fcf = op_cf + capex   # 設備投資は、支出がマイナスの値で入っている
        row = {
            "year": f.get("year") or int(end[:4]), "period_end": end,
            "revenue": rev, "op_income": op, "net_income": ni, "eps": eps,
            "dps": round(dps, 2) if dps is not None else None,
            "op_margin": _pct(op, rev), "net_margin": _pct(ni, rev),
            "revenue_growth": _growth(rev, prev and prev["revenue"]), "profit_growth": _growth(ni, prev and prev["net_income"]),
            "roe": _pct(ni, eq), "roa": _pct(ni, assets), "equity_ratio": _pct(eq, assets),
            "payout": _pct(dps, eps) if eps and eps > 0 else None,
            "per": round(px / eps, 1) if px and eps and eps > 0 else None,
            "pbr": round(px / (eq / sh), 2) if px and eq and sh and eq > 0 and sh > 0 else None,
            "debt": (b or {}).get("debt"), "cash": (b or {}).get("cash"),
            "op_cf": op_cf, "inv_cf": (c or {}).get("inv_cf"), "fin_cf": (c or {}).get("fin_cf"), "fcf": fcf,
        }
        rows.append(row)
        prev = row
    return rows
