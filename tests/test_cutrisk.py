from pipeline.cutrisk import cut_risk


def base(**over):
    m = {"payout": 40.0, "latest_loss": False, "annual_years": 10, "nocut_years": 10, "cash_div_cover": 3.0,
         "fwd_dps": 100.0, "ttm_dividend": 100.0, "risk_warnings": [], "yield": 3.5, "increase_years": 0, "is_financial": False}
    m.update(over)
    return m


def ids(r):
    return {f["id"] for f in r["factors"]}


def test_a_healthy_company_is_low():
    r = cut_risk(base())
    assert r["level"] == "低" and r["pts"] == 0 and r["factors"] == []


def test_payout_loss_cash_cover_and_the_companys_own_forecast_add_risk():
    assert cut_risk(base(payout=120.0))["pts"] == 3
    assert cut_risk(base(payout=85.0))["pts"] == 2 and cut_risk(base(payout=65.0))["pts"] == 1
    assert "loss" in ids(cut_risk(base(latest_loss=True)))
    assert "recent_cut" in ids(cut_risk(base(nocut_years=1)))
    assert cut_risk(base(cash_div_cover=0.8))["pts"] == 3 and cut_risk(base(cash_div_cover=1.2))["pts"] == 1
    r = cut_risk(base(fwd_dps=80.0))                                    # 会社の予想が、実績より20%低い
    assert "fwd_cut" in ids(r) and r["pts"] == 3


def test_levels_are_low_medium_high_by_points():
    assert cut_risk(base(payout=65.0))["level"] == "低"                  # 1点
    assert cut_risk(base(payout=85.0))["level"] == "中"                  # 2点
    assert cut_risk(base(payout=120.0, cash_div_cover=1.2))["level"] == "高"   # 3+1=4点


def test_a_payout_over_300_is_treated_as_a_possible_data_gap_not_as_certain_trouble():
    r = cut_risk(base(payout=1014.0))
    assert r["pts"] == 2 and "データのずれ" in r["factors"][0]["text"]


def test_safety_factors_reduce_points_but_not_below_zero():
    r = cut_risk(base(payout=65.0, debt_status="無借金", increase_years=12), "累進配当")
    assert r["pts"] == 0 and {"debt_free", "policy", "streak"} <= ids(r)
    assert cut_risk(base(debt_status="実質無借金"))["pts"] == 0


def test_financials_are_not_judged_by_operating_cash_flow_and_equity_ratio():
    r = cut_risk(base(is_financial=True, cash_div_cover=0.2, equity_ratio=5.0))
    assert "cash_cover" not in ids(r) and "equity" not in ids(r)


def test_too_little_data_is_not_called_low():
    r = cut_risk({"payout": None, "latest_loss": None, "annual_years": 0, "cash_div_cover": None, "fwd_dps": None, "ttm_dividend": None})
    assert r["level"] is None and r["checks"] == 0
