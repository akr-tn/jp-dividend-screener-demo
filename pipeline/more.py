"""画面・採点に使っていなかった、Yahooの値のうち、詳細に「ほかの指標」として出すもの。生データ(raw["info"]・raw["statements"])から作る。

生データには、Yahooが返した値の全部(info の全項目・決算表の全行)を残してあるので、ここに足りない項目は、取り直さずに、足せる。
採点・判定には、使わない(参考の表示だけ)。
"""

# info の項目 → (出す名前, 倍率)。率は、Yahooが 0.25 のように返すので、100倍して % にする
INFO_MAP = {
    "gross_margin": ("grossMargins", 100), "profit_margin": ("profitMargins", 100), "ebitda_margin": ("ebitdaMargins", 100),
    "quick_ratio": ("quickRatio", 1), "total_cash": ("totalCash", 1), "total_debt": ("totalDebt", 1),
    "book_value": ("bookValue", 1), "ebitda": ("ebitda", 1),
    "ma50": ("fiftyDayAverage", 1), "ma200": ("twoHundredDayAverage", 1),
    "avg_volume": ("averageVolume", 1), "avg_volume_10d": ("averageVolume10days", 1),
    "insiders_pct": ("heldPercentInsiders", 100), "eq_growth": ("earningsQuarterlyGrowth", 100),
    "last_dividend": ("lastDividendValue", 1), "ttm_dividend_yahoo": ("trailingAnnualDividendRate", 1),
}
# 決算表の項目 → (どの表か, 行の名前, 倍率)。最新の決算期の値を使う
STATEMENT_MAP = {
    "gross_profit": ("income", "Gross Profit", 1), "ebit": ("income", "EBIT", 1),
    "interest_expense": ("income", "Interest Expense", 1), "depreciation": ("income", "Reconciled Depreciation", 1),
    "tax_rate": ("income", "Tax Rate For Calcs", 100), "rnd": ("income", "Research And Development", 1),
    "working_capital": ("balance", "Working Capital", 1), "inventory": ("balance", "Inventory", 1),
    "receivables": ("balance", "Accounts Receivable", 1), "goodwill": ("balance", "Goodwill", 1),
    "minority": ("balance", "Minority Interest", 1),
}


def _latest(raw, table, row):
    """決算表の、その行の値が入っている、いちばん新しい決算期。(期末日, 値) か None"""
    for end in sorted(((raw.get("statements") or {}).get(table) or {}), reverse=True):
        v = ((raw["statements"][table] or {}).get(end) or {}).get(row)
        if v is not None:
            return end, v
    return None


def _round(v):
    return round(v, 2) if isinstance(v, float) else v


def build_more(raw: dict) -> dict | None:
    """{"fy": 最新の決算期の末日, "v": {項目: 値}}。取れた項目だけ。何もなければ None(古い生データ・サンプル)。"""
    info = raw.get("info") or {}
    v = {}
    for name, (key, scale) in INFO_MAP.items():
        x = info.get(key)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            v[name] = _round(x * scale)
    ends = []
    for name, (table, row, scale) in STATEMENT_MAP.items():
        got = _latest(raw, table, row)
        if got:
            v[name] = _round(got[1] * scale)
            ends.append(got[0]) if table == "income" else None
    if v.get("ebit") is not None and (v.get("interest_expense") or 0) > 0:
        v["interest_coverage"] = round(v["ebit"] / v["interest_expense"], 1)   # 利払いの何倍、稼いでいるか
    if not v:
        return None
    return {"fy": max(ends) if ends else None, "v": v}
