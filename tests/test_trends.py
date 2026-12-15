from pipeline.trends import build_trends


def fin(year, rev, op, ni, eps, end=None):
    return {"year": year, "period_end": end or f"{year}-03-31", "revenue": rev, "op_income": op, "net_income": ni, "eps": eps}


PRICES = [("2022-03-30", 1000.0), ("2023-03-30", 1500.0), ("2024-03-29", 2000.0)]


def test_trends_combine_income_balance_cashflow_and_dividends():
    raw = {
        "financials": [fin(2022, 1000, 100, 60, 30), fin(2023, 1100, 150, 90, 45), fin(2024, 1210, 120, 80, 40)],
        "balance": [{"period_end": f"{y}-03-31", "equity": 600.0 + 100 * i, "assets": 2000.0, "shares": 2.0} for i, y in enumerate((2022, 2023, 2024))],
        "cashflow": [{"period_end": f"{y}-03-31", "op_cf": 200.0, "capex": -50.0, "inv_cf": -80.0, "fin_cf": -90.0, "fcf": None} for y in (2022, 2023, 2024)],
    }
    rows = build_trends(raw, PRICES, {2022: 15.0, 2023: 20.0, 2024: 30.0})
    assert [r["year"] for r in rows] == [2022, 2023, 2024]
    r0, r1, r2 = rows
    assert r0["op_margin"] == 10.0 and r0["net_margin"] == 6.0
    assert r0["revenue_growth"] is None and r0["profit_growth"] is None        # 最初の期は、前の期がない
    assert r1["revenue_growth"] == 10.0 and r1["profit_growth"] == 50.0
    assert r2["profit_growth"] == -11.1                                        # 80 ÷ 90 − 1
    assert r0["roe"] == 10.0 and r0["equity_ratio"] == 30.0                    # 60÷600、600÷2000
    assert r0["payout"] == 50.0 and r1["payout"] == 44.4 and r2["payout"] == 75.0   # 配当÷EPS
    assert r0["per"] == 33.3 and r0["pbr"] == 3.33                             # 1000÷30、1000÷(600÷2)
    assert r0["fcf"] == 150.0                                                  # フリーCFが取れないときは、営業CF+設備投資(マイナス)
    assert (r0["inv_cf"], r0["fin_cf"]) == (-80.0, -90.0)


def test_trends_use_yahoo_free_cash_flow_when_available_and_skip_missing_values():
    raw = {"financials": [fin(2023, 1000, None, -10, -5)],   # 赤字・EPSがマイナス
           "balance": [], "cashflow": [{"period_end": "2023-03-31", "op_cf": 100.0, "capex": -30.0, "fcf": 55.0}]}
    (r,) = build_trends(raw, PRICES, {})
    assert r["fcf"] == 55.0                                    # Yahooの値を優先
    assert r["op_margin"] is None and r["roe"] is None and r["equity_ratio"] is None
    assert r["payout"] is None and r["per"] is None and r["pbr"] is None   # EPSがマイナス=意味のある値がない
    assert r["dps"] is None


def test_trends_match_periods_with_slightly_different_end_dates_and_fall_back_to_cashflow_axis():
    raw = {"financials": [fin(2023, 1000, 100, 50, 25, end="2023-03-31")],
           "balance": [{"period_end": "2023-04-02", "equity": 500.0, "assets": 1000.0, "shares": 2.0}],   # 数日のずれ
           "cashflow": []}
    (r,) = build_trends(raw, PRICES, {})
    assert r["equity_ratio"] == 50.0 and r["roe"] == 10.0
    only_cf = {"financials": [], "balance": [], "cashflow": [{"period_end": "2023-03-31", "op_cf": 10.0, "capex": -4.0}]}
    (r2,) = build_trends(only_cf, PRICES, {})
    assert r2["year"] == 2023 and r2["fcf"] == 6.0 and r2["revenue"] is None
    assert build_trends({}, PRICES, {}) == []                                   # 何もなければ、空
