import math

import pandas as pd

from pipeline import more, yahoo


def test_info_for_raw_keeps_every_single_value_and_drops_long_text_and_nested():
    info = {"marketCap": 5e11, "trailingPE": 8.4, "sector": "Industrials", "isEsgPopulated": False, "x": None,
            "longBusinessSummary": "long " * 100, "companyOfficers": [{"name": "A"}], "nested": {"a": 1},
            "bad": float("nan"), "inf": float("inf"), "name": "n" * 500}
    out = yahoo.info_for_raw(info)
    assert out["marketCap"] == 5e11 and out["sector"] == "Industrials" and out["isEsgPopulated"] is False and out["x"] is None
    assert "longBusinessSummary" not in out and "companyOfficers" not in out and "nested" not in out
    assert "bad" not in out and "inf" not in out and len(out["name"]) == 200
    assert yahoo.info_for_raw(None) == {}


def test_statement_all_keeps_all_rows_by_period_and_skips_missing_values():
    cols = [pd.Timestamp("2025-03-31"), pd.Timestamp("2024-03-31")]
    df = pd.DataFrame({"Gross Profit": [100.0, math.nan], "EBIT": [40.0, 30.0], "Weird": ["x", "y"]}, index=cols).T
    out = yahoo.statement_all(df)
    assert out == {"2025-03-31": {"Gross Profit": 100.0, "EBIT": 40.0}, "2024-03-31": {"EBIT": 30.0}}


def test_build_more_takes_info_ratios_and_the_latest_statement_values():
    raw = {"info": {"grossMargins": 0.2534, "quickRatio": 1.2, "totalDebt": 3e11, "fiftyDayAverage": 3000.5, "heldPercentInsiders": 0.031},
           "statements": {"income": {"2025-03-31": {"EBIT": 400.0, "Interest Expense": 20.0, "Gross Profit": 900.0},
                                      "2024-03-31": {"EBIT": 300.0, "Interest Expense": 25.0, "Gross Profit": 800.0}},
                          "balance": {"2025-03-31": {"Goodwill": 5.0}, "2024-03-31": {"Goodwill": 4.0, "Inventory": 77.0}}}}
    m = more.build_more(raw)
    v = m["v"]
    assert m["fy"] == "2025-03-31"
    assert v["gross_margin"] == 25.34 and v["quick_ratio"] == 1.2 and v["total_debt"] == 3e11 and v["ma50"] == 3000.5 and v["insiders_pct"] == 3.1
    assert v["ebit"] == 400.0 and v["gross_profit"] == 900.0 and v["goodwill"] == 5.0
    assert v["inventory"] == 77.0                          # 最新の期に無い行は、その行がある、いちばん新しい期の値
    assert v["interest_coverage"] == 20.0                  # 400 ÷ 20
    assert "profit_margin" not in v and "rnd" not in v     # 取れなかった項目は、出さない


def test_build_more_returns_none_for_old_raw_and_skips_coverage_without_interest():
    assert more.build_more({}) is None and more.build_more({"info": {}, "statements": {}}) is None
    m = more.build_more({"statements": {"income": {"2025-03-31": {"EBIT": 400.0, "Interest Expense": 0.0}}}})
    assert "interest_coverage" not in m["v"]
