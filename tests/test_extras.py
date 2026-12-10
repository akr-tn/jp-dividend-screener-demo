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
    assert all(v is None for v in x.values())
    z = build_extras(raw(financials=[{"period_end": "2026-03-31", "net_income": -5.0}]), TODAY, 5000.0)
    assert z["total_return"] is None      # 赤字のときは、総還元性向を出さない
