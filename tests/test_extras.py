from datetime import date

from pipeline.extras import build_extras

TODAY = date(2026, 12, 10)


def raw(**kw):
    base = {"fundamentals": {"fwd_per": 12.5, "fwd_eps": 200.0, "yield5y_avg": 2.8, "inst_pct": 35.0,
                             "ex_div_date": "2027-03-30", "earnings_date": "2026-11-04",
                             "target_mean": 5400.0, "target_n": 8, "rec_key": "buy"},
            "financials": [{"period_end": "2026-03-31", "net_income": 1000.0}],
            "cashflow": [{"period_end": "2025-03-31", "op_cf": 1.0, "div_paid": 1.0, "buyback": 0.0},
                         {"period_end": "2026-03-31", "op_cf": 1500.0, "div_paid": 300.0, "buyback": 200.0}]}
    base.update(kw)
    return base


def test_extras_derives_cash_cover_and_total_return_from_latest_year():
    x = build_extras(raw(), TODAY, 5000.0)
    assert (x["cf_year"], x["cash_div_cover"], x["total_return"]) == ("2026", 5.0, 50.0)   # (300+200)/1000
    assert x["target_gap"] == 8.0 and x["target_n"] == 8


def test_extras_hides_past_dates_and_thin_analyst_coverage():
    x = build_extras(raw(), TODAY, 5000.0)
    assert x["ex_div_date"] == "2027-03-30" and x["next_earnings"] is None     # 決算日は過去なので出さない
    r = raw(); r["fundamentals"]["target_n"] = 2
    y = build_extras(r, TODAY, 5000.0)
    assert y["target_mean"] is None and y["target_gap"] is None and y["rec_key"] is None


def test_extras_tolerates_old_data_without_cashflow_or_fields():
    x = build_extras({"fundamentals": {}}, TODAY, None)
    assert all(v is None for k, v in x.items() if k != "fwd_warn")
    assert x["fwd_warn"] is False                                   # 注意書きは、予想配当が無いときは、出さない
    z = build_extras(raw(financials=[{"period_end": "2026-03-31", "net_income": -5.0}]), TODAY, 5000.0)
    assert z["total_return"] is None      # 赤字のときは、総還元性向を出さない


def test_forward_yield_uses_yahoo_dividend_rate_over_our_price():
    r = raw()
    r["fundamentals"]["fwd_dps"] = 52.0
    x = build_extras(r, TODAY, 1300.0, 49.0)
    assert x["fwd_dps"] == 52.0 and x["fwd_yield"] == 4.0          # 52 ÷ 1300
    assert x["fwd_diff"] == 6.1 and x["fwd_warn"] is False          # 実績(49円)より +6.1%


def test_forward_yield_warns_when_far_from_actual():
    r = raw()
    r["fundamentals"]["fwd_dps"] = 136.0
    x = build_extras(r, TODAY, 6000.0, 266.0)                       # 特別配当が実績に入っている例
    assert x["fwd_diff"] == -48.9 and x["fwd_warn"] is True


def test_forward_yield_is_empty_without_rate_or_price():
    assert build_extras(raw(), TODAY, 1300.0, 49.0)["fwd_yield"] is None        # 予想配当が無い(ETF・REITなど)
    r = raw(); r["fundamentals"]["fwd_dps"] = 52.0
    x = build_extras(r, TODAY, None, 49.0)
    assert x["fwd_yield"] is None and x["fwd_warn"] is False
    r["fundamentals"]["fwd_dps"] = 52.0
    assert build_extras(r, TODAY, 1300.0, None)["fwd_diff"] is None             # 実績が無ければ、差は出さない


def test_forward_dividend_is_dropped_right_after_a_split_day_dividend_fix():
    """Yahooの予想配当(dividendRate)は、直す前の配当から作られていて、分割前の額になっていることがある(宝&CO: 180円で、利回り12.7%)。直した直後は使わない"""
    f = {"fwd_dps": 180.0}
    assert build_extras({"fundamentals": f}, TODAY, 1418.0, 50.0)["fwd_dps"] == 180.0
    fixed = build_extras({"fundamentals": f, "div_fixes": [["2026-11-27", 90.0, 30.0, 3.0]]}, TODAY, 1418.0, 50.0)
    assert fixed["fwd_dps"] is None and fixed["fwd_yield"] is None and fixed["fwd_warn"] is False
    old = build_extras({"fundamentals": f, "div_fixes": [["2024-11-27", 90.0, 30.0, 3.0]]}, TODAY, 1418.0, 50.0)   # 1年以上前の分割: 使う
    assert old["fwd_dps"] == 180.0
