from pipeline.risk import risk_warnings


def tr(**series):
    n = max(len(v) for v in series.values())
    return [{k: v[i] for k, v in series.items() if i < len(v)} for i in range(n)]


def test_payout_jump_needs_both_a_big_rise_and_a_high_level():
    assert any("急上昇" in w for w in risk_warnings({}, tr(payout=[40.0, 75.0])))
    assert risk_warnings({}, tr(payout=[40.0, 55.0])) == []        # 上がっても、70%未満
    assert risk_warnings({}, tr(payout=[72.0, 80.0])) == []        # 高いが、急に上がってはいない
    assert risk_warnings({}, tr(payout=[80.0])) == []              # 1期だけでは、比べられない


def test_operating_cf_needs_three_periods_and_a_sustained_fall():
    assert any("2期連続で減り" in w for w in risk_warnings({}, tr(op_cf=[100.0, 80.0, 60.0])))   # 2期前より40%減
    assert risk_warnings({}, tr(op_cf=[100.0, 60.0, 80.0])) == []       # 戻している(単年のゆれ)
    assert risk_warnings({}, tr(op_cf=[100.0, 90.0, 80.0])) == []       # 減っても、2割まで
    assert risk_warnings({}, tr(op_cf=[100.0, 40.0])) == []             # 2期では、判断しない
    assert any("マイナスに転じ" in w for w in risk_warnings({}, tr(op_cf=[100.0, 50.0, -10.0])))


def test_multi_year_fcf_shortfall_and_financials_are_skipped():
    m = {"fcf_cover_multi": {"ratio": 0.6, "years": 4, "negative_years": 2, "from": "a", "to": "b"}}
    assert any("フリーキャッシュフロー" in w for w in risk_warnings(m, []))
    assert risk_warnings({**m, "fcf_cover_multi": {**m["fcf_cover_multi"], "ratio": 1.4}}, []) == []
    assert risk_warnings({**m, "is_financial": True}, tr(op_cf=[100.0, 50.0, -10.0])) == []   # 金融業は、営業CF・FCFの見方が違う


def test_forecast_dividend_lower_than_actual():
    assert any("会社予想" in w for w in risk_warnings({"fwd_dps": 40.0, "ttm_dividend": 50.0}, []))   # 20%低い
    assert risk_warnings({"fwd_dps": 48.0, "ttm_dividend": 50.0}, []) == []                          # 4%低いだけ
    assert risk_warnings({"fwd_dps": 20.0, "ttm_dividend": 50.0, "fwd_warn": True}, []) == []         # 分割などで基準がずれている疑いは、警告にしない
    assert risk_warnings({"fwd_dps": None, "ttm_dividend": 50.0}, []) == []
