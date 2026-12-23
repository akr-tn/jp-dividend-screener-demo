"""会社予想の減配を、警告・減配リスクに反映する。急落と悪化が重なる銘柄を、候補にしない。"""
from datetime import date

from pipeline import metrics
from pipeline.cutrisk import cut_risk
from pipeline.risk import forecast_cut, risk_warnings
from pipeline.scoring import WARNING_CAP, buy_signal


def co(est, base, **over):
    return {"est_src": "company", "est_dividend": est, "fy_base": base, "ttm_dividend": base, **over}


def test_company_forecast_cut_is_warned_even_when_it_is_large():
    # 川岸工業の形: 会社予想は144円→100円。Yahooの値も同じだが、30%以上違うので fwd_warn が付き、以前は、どちらも無視していた
    m = co(100.0, 144.0, fwd_dps=100.0, fwd_warn=True)
    w = risk_warnings(m, [])
    assert len(w) == 1 and "会社予想" in w[0] and "100円" in w[0] and "144円" in w[0] and "31%" in w[0]
    assert {f["id"] for f in cut_risk(m)["factors"]} >= {"fwd_cut"}


def test_company_forecast_wins_over_yahoo():
    assert risk_warnings(co(60.0, 58.0, ttm_dividend=68.0, fwd_dps=60.0), []) == []      # 前期より増える。直近12か月の額(権利落ち日のずれ)とは比べない
    assert risk_warnings(co(100.0, 100.0, fwd_dps=80.0), []) == []                        # 会社が据え置きと言っている
    assert forecast_cut(co(95.1, 100.0)) is None and forecast_cut(co(95.0, 100.0))["pct"] == 5
    assert forecast_cut(co(0.0, 40.0))["pct"] == 100                                      # 無配の予想
    assert forecast_cut(co(40.0, None)) is None


def test_yahoo_is_used_only_without_a_company_forecast_and_is_named_as_yahoo():
    w = risk_warnings({"est_src": "estimate", "est_dividend": 50.0, "fwd_dps": 40.0, "ttm_dividend": 50.0}, [])
    assert len(w) == 1 and "Yahoo" in w[0] and "会社予想" not in w[0]


def test_a_forecast_that_looks_like_a_split_is_warned_but_says_so():
    assert "分割" in risk_warnings(co(5.0, 10.0), [])[0]
    assert "分割" not in risk_warnings(co(100.0, 144.0), [])[0]


def test_losing_only_a_special_dividend_is_not_a_cut():
    f = metrics.regular_base
    assert f({2024: 50.0, 2025: 75.0}, 2025, 50.0) == 50.0        # 75円は記念配当込み。元の50円に戻るだけ
    assert f({2024: 50.0, 2025: 55.0}, 2025, 40.0) == 55.0        # ふつうの減配
    assert f({2024: 50.0, 2025: 75.0}, 2025, 72.0) == 75.0        # 大きくは戻らない
    assert f({2025: 75.0}, 2025, 40.0) == 75.0 and f({}, 2025, 40.0) is None


def test_drop_with_weakness_is_not_a_candidate():
    m = {"price": 100, "yield": 4.0, "yield_percentile": 95, "yield_pct_3y": 95, "yield_pct_5y": 95, "yield_avg": 3.0, "payout": 30, "nocut_years": 20,
         "increase_years": 5, "annual_years": 20, "per": 8, "pbr": 0.7, "price_pos": 10, "drawdown_3y": -45, "roe": 12, "op_margin": 17, "dividend_cagr": 8,
         "eps_cagr": 10, "revenue_growth": 8, "equity_ratio": 70, "debt_to_equity": 5, "current_ratio": 3, "market_cap": 2e11, "earnings_stable": True, "latest_loss": False}
    assert buy_signal({**m, "drop_weak": False})["label"] == "買い時"
    s = buy_signal({**m, "drop_weak": True})
    assert s["drop_gate"] == {"limited": True} and s["score"] == WARNING_CAP and s["raw_score"] > WARNING_CAP and s["label"] == "検討"


def test_weakness_prefers_the_quarter_we_computed_over_yahoos_growth():
    q = lambda **i: {"quarter_yoy": {"stale": False, "items": {"net_income": i}}, "nocut_years": 10, "annual_years": 10}
    assert not metrics.drop_has_weakness({**q(kind="pct", pct=5.0), "earnings_growth": -100.0})   # Yahooの値だけがおかしい
    assert metrics.drop_has_weakness({**q(kind="pct", pct=-28.6), "earnings_growth": 10.0})
    assert metrics.drop_has_weakness(q(kind="赤字転落", pct=None))
    assert metrics.drop_has_weakness({"quarter_yoy": {"stale": True, "items": {"net_income": {"kind": "pct", "pct": 5.0}}}, "earnings_growth": -30})
