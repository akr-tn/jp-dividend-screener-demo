from pipeline.scoring import WARNING_CAP, buy_signal, label_for, warnings_for

GOOD = {
    "yield_percentile": 90, "yield_avg": 3.0, "yield_years": 10.0, "per": 10, "pbr": 0.9, "nocut_years": 12, "payout": 40,
    "earnings_stable": True, "increase_years": 6, "dividend_cagr": 8, "revenue_growth": 6, "earnings_growth": 12,
    "roe": 12, "op_margin": 12, "ma200_dev": -8, "pos52": 20, "yield": 4.0, "annual_years": 8,
    "per_vs_sector": 0.7, "pbr_vs_sector": 0.7, "debt_to_equity": 30, "current_ratio": 2.0,
    "fcf_coverage": 2.5, "volatility": 15, "avg_turnover": 5e8,
}
BAD = {
    "yield_percentile": 5, "yield_avg": 3.0, "yield_years": 10.0, "per": 40, "pbr": 4, "nocut_years": 0, "payout": 120,
    "earnings_stable": False, "increase_years": 0, "dividend_cagr": -5, "revenue_growth": -8, "earnings_growth": -20,
    "roe": 2, "op_margin": 1, "ma200_dev": 30, "pos52": 95, "yield": 2.0, "annual_years": 8,
    "per_vs_sector": 1.8, "pbr_vs_sector": 2.0, "debt_to_equity": 400, "current_ratio": 0.5,
    "fcf_coverage": -1.0, "volatility": 60, "avg_turnover": 2e7,
}


def test_labels():
    assert label_for(70) == "買い時" and label_for(69) == "検討"
    assert label_for(50) == "検討" and label_for(49) == "様子見"


def test_best_case_is_100_with_all_eight_categories():
    sig = buy_signal(GOOD)
    assert (sig["score"], sig["label"], sig["warnings"]) == (100, "買い時", [])
    assert [c["key"] for c in sig["categories"]] == [
        "valuation", "stability", "health", "cashflow", "growth", "quality", "timing", "market"]
    assert sum(c["max"] for c in sig["categories"]) == 100
    assert all(c["score"] == c["max"] for c in sig["categories"])


def test_worst_case_is_wait():
    sig = buy_signal(BAD)
    assert sig["label"] == "様子見" and sig["score"] < 20


def test_missing_metrics_are_excluded_not_penalised():
    sig = buy_signal({"nocut_years": 10, "increase_years": 5})  # 取れた2ルールだけで満点
    assert sig["score"] == 100 and len(sig["reasons"]) == 2


def test_each_reason_has_category():
    assert all(r["category"] for r in buy_signal(GOOD)["reasons"])


def test_warning_caps_score_below_buy():
    risky = {**GOOD, "payout": 130}  # 他が満点でも、配当性向100%超なら買い時にしない
    sig = buy_signal(risky)
    assert sig["raw_score"] > WARNING_CAP and sig["score"] == WARNING_CAP
    assert sig["label"] == "検討" and sig["warnings"]


def test_warnings():
    assert warnings_for(GOOD) == []
    assert any("100%超" in w for w in warnings_for({"payout": 101}))
    assert any("利回り" in w for w in warnings_for({"yield": 9.0}))
    assert any("赤字" in w for w in warnings_for({"latest_loss": True}))
    assert any("減配" in w for w in warnings_for({"nocut_years": 1, "annual_years": 6}))
    assert warnings_for({"nocut_years": 1, "annual_years": 2}) == []  # 履歴が短ければ判定しない


def test_financial_company_without_cashflow_data_is_not_penalised():
    # 金融業などで流動比率・FCF・同業比が取れなくても、取れた指標だけで正規化される
    m = {k: v for k, v in GOOD.items() if k not in ("current_ratio", "fcf_coverage", "per_vs_sector", "pbr_vs_sector")}
    sig = buy_signal(m)
    assert sig["score"] == 100
    assert {c["key"] for c in sig["categories"]} >= {"health"}  # D/E だけで健全性を評価


def test_health_and_cashflow_rules():
    weak = {**GOOD, "debt_to_equity": 400, "current_ratio": 0.5, "fcf_coverage": -0.5}
    sig = buy_signal(weak)
    cats = {c["key"]: c for c in sig["categories"]}
    assert cats["health"]["score"] == 0 and cats["cashflow"]["score"] == 0
    assert sig["score"] < buy_signal(GOOD)["score"]


def test_sector_relative_rule():
    cheap = buy_signal({**GOOD, "per_vs_sector": 0.6, "pbr_vs_sector": 0.7})
    dear = buy_signal({**GOOD, "per_vs_sector": 1.6, "pbr_vs_sector": 1.8})
    assert cheap["score"] > dear["score"]
    texts = [r["text"] for r in cheap["reasons"]]
    assert any("同業中央値比" in t for t in texts)


def test_illiquid_warning():
    assert any("売買代金" in w for w in warnings_for({"avg_turnover": 5e6}))
    assert warnings_for({"avg_turnover": 5e7}) == []


def test_yield_reason_states_actual_span():
    long_ = buy_signal({**GOOD, "yield_years": 10.0})
    short = buy_signal({**GOOD, "yield_years": 6.5})
    assert any("過去10年の上位" in r["text"] for r in long_["reasons"])
    assert any("過去6.5年の上位" in r["text"] for r in short["reasons"])   # 履歴が短い銘柄は実際の期間を表示
