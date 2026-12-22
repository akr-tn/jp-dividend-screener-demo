from pipeline.scoring import _pbr, _yield_level, BUY_MIN_MARKET_CAP, LABEL_BUY, MIN_RELIABILITY, THRESHOLD_BUY, WARNING_CAP, buy_signal, label_for, size_limit, valuation_gate, warnings_for

GOOD = {
    "yield_percentile": 90, "yield_avg": 3.0, "yield_years": 10.0, "per": 10, "pbr": 0.9, "nocut_years": 12, "payout": 40,
    "earnings_stable": True, "increase_years": 6, "dividend_cagr": 8, "revenue_growth": 6, "earnings_growth": 12,
    "roe": 12, "op_margin": 12, "ma200_dev": -8, "pos52": 20, "yield": 4.0, "annual_years": 8,
    "per_vs_sector": 0.7, "pbr_vs_sector": 0.7, "debt_to_equity": 30, "current_ratio": 2.0,
    "fcf_coverage": 2.5, "cash_div_cover": 3.5, "volatility": 15, "avg_turnover": 5e8, "equity_ratio": 60, "eps_cagr": 12, "eps_years": 5,
    "yield_pct_3y": 90, "yield_pct_5y": 90, "per_vs_self": 0.6, "per_median": 16.0, "per_hist_n": 4,
    "pbr_vs_self": 0.6, "pbr_median": 1.5, "pbr_hist_n": 4, "price_pos": 10, "drawdown_3y": -35, "rsi14": 25,
}
BAD = {
    "yield_percentile": 5, "yield_avg": 3.0, "yield_years": 10.0, "per": 40, "pbr": 4, "nocut_years": 0, "payout": 120,
    "earnings_stable": False, "increase_years": 0, "dividend_cagr": -5, "revenue_growth": -8, "earnings_growth": -20,
    "roe": 2, "op_margin": 1, "ma200_dev": 30, "pos52": 95, "yield": 2.0, "annual_years": 8,
    "per_vs_sector": 1.8, "pbr_vs_sector": 2.0, "debt_to_equity": 400, "current_ratio": 0.5,
    "fcf_coverage": -1.0, "cash_div_cover": 0.5, "volatility": 60, "avg_turnover": 2e7, "equity_ratio": 10, "eps_cagr": -8, "eps_years": 5,
    "yield_pct_3y": 5, "yield_pct_5y": 5, "per_vs_self": 1.6, "per_median": 15.0, "per_hist_n": 4,
    "pbr_vs_self": 1.5, "pbr_median": 1.2, "pbr_hist_n": 4, "price_pos": 95, "drawdown_3y": -2, "rsi14": 80,
}


def test_labels():
    assert label_for(70) == "買い時" and label_for(69) == "検討"
    assert label_for(65) == "検討" and label_for(64) == "様子見"
    assert label_for(50) == "様子見" and label_for(49) == "見送り"


def test_best_case_is_100_with_all_eight_categories():
    sig = buy_signal(GOOD)
    assert (sig["score"], sig["label"], sig["warnings"]) == (100, "買い時", [])
    assert [c["key"] for c in sig["categories"]] == [
        "yield", "valuation", "timing", "stability", "health", "market", "growth", "quality"]
    assert sum(c["max"] for c in sig["categories"]) == 100
    assert all(c["score"] == c["max"] for c in sig["categories"])


def test_worst_case_is_wait():
    sig = buy_signal(BAD)
    assert sig["label"] == "見送り" and sig["score"] < 20


def test_missing_metrics_are_excluded_not_penalised():
    sig = buy_signal({"nocut_years": 10, "increase_years": 5})  # 取れた2ルールだけで満点(素点)
    assert sig["raw_score"] == 100 and len(sig["reasons"]) == 2
    assert sig["score"] == WARNING_CAP   # ただし過去比較ができない銘柄は、買い時にしない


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
    assert any("純利益がマイナス" in w for w in warnings_for({"latest_loss": True}))
    assert any("減配" in w for w in warnings_for({"nocut_years": 1, "annual_years": 6}))
    assert warnings_for({"nocut_years": 1, "annual_years": 2}) == []  # 履歴が短ければ判定しない


def test_financial_company_without_cashflow_data_is_not_penalised():
    # 金融業などで流動比率・FCF・同業比が取れなくても、取れた指標だけで正規化される
    m = {k: v for k, v in GOOD.items() if k not in ("current_ratio", "fcf_coverage", "per_vs_sector", "pbr_vs_sector")}
    sig = buy_signal(m)
    assert sig["score"] == 100
    assert {c["key"] for c in sig["categories"]} >= {"health"}  # D/E だけで健全性を評価


def test_health_and_cashflow_rules():
    weak = {**GOOD, "debt_to_equity": 400, "current_ratio": 0.5, "equity_ratio": 5, "fcf_coverage": -0.5,
            "volatility": 60, "avg_turnover": 1e6}
    sig = buy_signal(weak)
    cats = {c["key"]: c for c in sig["categories"]}
    assert cats["health"]["score"] == 0 and cats["market"]["score"] == 0   # 負債・流動比率・自己資本比率、株価の変動・売買代金が、すべて最低
    assert cats["stability"]["score"] == cats["stability"]["max"] - 3   # フリーCFのカバーだけが、0点になる(配当の安定性の、3点分)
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
    assert any("10年 上位" in r["text"] for r in long_["reasons"])
    assert any("6.5年 上位" in r["text"] for r in short["reasons"])   # 履歴が短い銘柄は実際の期間を表示


def test_valuation_has_largest_weight_and_past_comparison_rules():
    sig = buy_signal(GOOD)
    val = next(c for c in sig["categories"] if c["key"] == "valuation")
    yld = next(c for c in sig["categories"] if c["key"] == "yield")
    tim = next(c for c in sig["categories"] if c["key"] == "timing")
    assert (yld["max"], val["max"], tim["max"]) == (15, 16, 9)   # 割安度40 = 利回り15 + 株価の割安度16 + タイミング9
    texts = " ".join(r["text"] for r in sig["reasons"] if r["category"] in ("yield", "valuation"))
    for needle in ("利回りの水準", "利回りの位置", "PERは自身の過去", "PBRは自身の過去", "株価位置"):
        assert needle in texts


def test_yield_position_blends_windows_and_survives_missing_windows():
    only10 = {**GOOD, "yield_pct_3y": None, "yield_pct_5y": None}
    assert buy_signal(only10)["raw_score"] == 100                       # 10年だけでも採点できる
    mixed = {"yield_pct_3y": 20, "yield_pct_5y": 40, "yield_percentile": 90, "yield_avg": 3.0, "yield_years": 10.0}
    reason = buy_signal(mixed)["reasons"][0]
    assert "3年 上位80%" in reason["text"] and "10年 上位10%" in reason["text"] and not reason["ok"]  # 平均50 → 割安とは数えない


def test_per_pbr_vs_self_need_enough_history():
    assert not any("自身の過去" in r["text"] for r in buy_signal({**GOOD, "per_vs_self": None, "pbr_vs_self": None})["reasons"])


def test_gate_needs_two_favorable_measures():
    one = {"yield_pct_3y": 90, "yield_pct_5y": 90, "yield_percentile": 90, "per_vs_self": 1.2, "pbr_vs_self": 1.3, "price_pos": 80}
    g = valuation_gate(one)
    assert not g["passed"] and g["favorable"] == ["利回り"] and g["need"] == 2
    two = {**one, "per_vs_self": 0.8}
    assert valuation_gate(two)["passed"] and valuation_gate(two)["favorable"] == ["利回り", "PER"]


def test_gate_with_few_measures():
    assert valuation_gate({"yield_percentile": 80})["passed"]            # 物差しが1つなら、それが割安なら通す
    assert not valuation_gate({"yield_percentile": 20})["passed"]
    assert not valuation_gate({})["passed"]                               # 過去比較が1つもできなければ通さない


def test_gate_caps_score_below_buy_even_without_warnings():
    other_fund = {k: v for k, v in GOOD.items() if k not in ("yield_pct_3y", "yield_pct_5y", "per_vs_self", "pbr_vs_self", "price_pos")}
    only_yield = {**other_fund, "yield_percentile": 90, "per_vs_self": 1.3, "pbr_vs_self": 1.3, "price_pos": 90}
    sig = buy_signal(only_yield)
    assert sig["warnings"] == [] and not sig["gate"]["passed"]
    assert sig["raw_score"] >= 70 and sig["score"] == WARNING_CAP and sig["label"] == "検討"


def test_small_cap_is_never_buy_even_with_a_perfect_score():
    sig = buy_signal({**GOOD, "market_cap": BUY_MIN_MARKET_CAP - 1})
    assert sig["warnings"] == [] and sig["gate"]["passed"]
    assert sig["size_limit"]["limited"] and sig["raw_score"] > WARNING_CAP
    assert sig["score"] == WARNING_CAP and sig["label"] == "検討"


def test_market_cap_at_the_limit_or_unknown_is_not_limited():
    assert not size_limit({"market_cap": BUY_MIN_MARKET_CAP})["limited"]      # ちょうど下限は、除かない
    assert not size_limit({})["limited"]                                       # 取れないときは、除かない
    assert buy_signal({**GOOD, "market_cap": BUY_MIN_MARKET_CAP})["label"] == "買い時"
    assert buy_signal(GOOD)["label"] == "買い時"


def _level(y):
    r = _yield_level({"yield": y})
    return {"pts": r.pts, "ok": r.ok}


def test_yield_level_rewards_3_to_5_and_gives_nothing_above_6():
    # バックテストで、3〜5%が最も良く、6%以上は悪かった。範囲の端は、下限を含み、上限を含まない
    assert _level(3.0)["pts"] == 13 and _level(4.99)["pts"] == 13
    assert _level(5.0)["pts"] == 9 and _level(5.99)["pts"] == 9
    assert _level(2.5)["pts"] == 6 and _level(2.0)["pts"] == 2 and _level(1.9)["pts"] == 0
    assert _level(6.0)["pts"] == 4 and _level(7.9)["pts"] == 4 and _level(8.0)["pts"] == 0
    assert _level(4.0)["ok"] and not _level(6.5)["ok"] and not _level(2.9)["ok"]
    assert _yield_level({"nocut_years": 1}) is None          # 利回りが無ければ、この規則は対象外


def test_streak_weights_are_small_and_do_not_reward_long_streaks_more():
    # 非減配・連続増配は、下振れを小さくするだけで、平均リターンを上げなかったので、配点を薄くした
    long = buy_signal({"nocut_years": 30, "increase_years": 20})
    mid = buy_signal({"nocut_years": 10, "increase_years": 3})
    assert long["raw_score"] == mid["raw_score"] == 100     # 10年・3年で、満点に届く
    assert buy_signal({"nocut_years": 5, "increase_years": 1})["raw_score"] == round(100 * (2 / 3 * 4) / (4 + 3))   # 非減配5年は2/3点。連続増配1年は0点
    stab = next(c for c in buy_signal(GOOD)["categories"] if c["key"] == "stability")
    assert stab["max"] == 18   # 連続増配は、安定性ではなく、成長性に入る


def test_weights_add_up_to_100_by_group():
    from pipeline.scoring import GROUP_NOMINAL, GROUPS, RULES, WEIGHTS
    assert set(WEIGHTS) == {f.__name__ for f in RULES}          # すべてのルールに配点がある
    assert sum(WEIGHTS.values()) == 100 and sum(GROUP_NOMINAL.values()) == 100
    sig = buy_signal(GOOD)
    cat = {c["key"]: c["max"] for c in sig["categories"]}
    for key, _, cats in GROUPS:
        assert sum(cat[c] for c in cats) == GROUP_NOMINAL[key]   # 観点の合計が、3つの点数の満点に一致する
    assert next(c for c in sig["categories"] if c["key"] == "growth")["max"] == 12
    assert next(c for c in sig["categories"] if c["key"] == "quality")["max"] == 18   # 収益性 = ROE 6 + 営業利益率 4 + EPS成長 5 + 売上成長 3
    for g in sig["groups"]:
        assert g["categories"]                                # 3つの点数ごとに、含む観点を持つ


def test_three_scores_are_separate_and_normalized():
    g = {x["key"]: x for x in buy_signal(GOOD)["groups"]}
    assert [x["label"] for x in buy_signal(GOOD)["groups"]] == ["割安度", "安定性", "成長性"]
    assert g["value"]["score"] == g["stability"]["score"] == g["growth"]["score"] == 100
    assert all(x["available"] == 1.0 for x in g.values())      # すべての指標が使えた
    b = {x["key"]: x for x in buy_signal(BAD)["groups"]}
    assert b["stability"]["score"] < 30 and b["growth"]["score"] < 30
    only = {x["key"]: x for x in buy_signal({"nocut_years": 10})["groups"]}
    assert only["value"]["score"] is None and only["value"]["available"] == 0       # 指標がなければ、点数は出さない
    assert only["growth"]["available"] == 0.1                                      # 連続増配(3点)だけ。使えた配点の割合は、10%


def test_stable_and_growing_is_needed_to_be_buy():
    # 割安(利回り・PER・PBR・株価位置)は満点でも、安定性・成長性が低ければ、「買い時」にしない
    weak = {**GOOD, "nocut_years": 0, "payout": 85, "earnings_stable": False, "debt_to_equity": 300, "current_ratio": 0.6,
            "equity_ratio": 8, "fcf_coverage": -1, "volatility": 60, "avg_turnover": 1.5e7,
            "dividend_cagr": -5, "increase_years": 0, "revenue_growth": -8, "earnings_growth": -20, "eps_cagr": -8,
            "roe": 2, "op_margin": 1, "latest_loss": False}
    sig = buy_signal(weak)
    assert not sig["balance_gate"]["passed"] and set(sig["balance_gate"]["failed"]) == {"安定性", "成長性"}
    assert sig["score"] <= WARNING_CAP and sig["label"] != "買い時"
    # 成長性も割安度も満点で、安定性だけが低い銘柄: 素点は70以上でも、「買い時」にならない
    unstable = {**GOOD, "payout": 85, "earnings_stable": False, "debt_to_equity": 300, "current_ratio": 0.6, "equity_ratio": 8,
                "fcf_coverage": -1, "volatility": 60, "avg_turnover": 1.5e7}
    sig = buy_signal(unstable)
    assert sig["warnings"] == [] and sig["raw_score"] >= 70
    assert sig["balance_gate"]["failed"] == ["安定性"] and sig["score"] == WARNING_CAP and sig["label"] == "検討"
    assert buy_signal(GOOD)["balance_gate"] == {"passed": True, "failed": [], "need": {"stability": 50, "growth": 40}}


def test_balance_gate_is_skipped_when_few_measures_are_available():
    # 割安度の指標だけで、安定性・成長性の指標がほとんど取れない銘柄は、そこでは、除かない
    sig = buy_signal({"yield": 4.0, "yield_percentile": 90, "yield_avg": 3.0, "yield_years": 10.0, "yield_pct_3y": 90, "yield_pct_5y": 90,
                      "per_vs_self": 0.6, "per_median": 16.0, "per_hist_n": 4, "price_pos": 10, "drawdown_3y": -35, "roe": 1.0})
    assert sig["balance_gate"]["passed"]                       # 成長性は、ROEだけ(満点の20%)で、判定しない


def test_equity_ratio_and_eps_cagr_rules():
    from pipeline.scoring import _eps_cagr, _equity_ratio
    assert _equity_ratio({"equity_ratio": 60}).pts == 3 and _equity_ratio({"equity_ratio": 40}).pts == 2
    assert _equity_ratio({"equity_ratio": 15}).pts == 0 and _equity_ratio({"equity_ratio": None}) is None
    assert _equity_ratio({"equity_ratio": 40}).ok and not _equity_ratio({"equity_ratio": 39}).ok
    assert _eps_cagr({"eps_cagr": 12}).pts == 5 and _eps_cagr({"eps_cagr": 6}).pts == 4 and _eps_cagr({"eps_cagr": -3}).pts == 0
    assert _eps_cagr({"eps_cagr": None}) is None and "5期" in _eps_cagr({"eps_cagr": 4, "eps_years": 5}).text


def test_each_category_lists_its_indicators_and_missing_ones():
    from pipeline.scoring import RULE_INFO, RULES, WEIGHTS, _scaled
    assert set(RULE_INFO) == set(WEIGHTS) == {f.__name__ for f in RULES}
    for f in RULES:                                   # 指標名の対応表と、ルール本体の観点が、ずれていない
        r = _scaled(f, GOOD)
        if r:
            assert RULE_INFO[f.__name__][0] == r.category, f.__name__
    sig = buy_signal(GOOD)
    assert all("pts" in r and "max" in r for r in sig["reasons"])
    assert all(c["missing"] == [] for c in sig["categories"])      # すべて取れていれば、外れた指標はない
    part = buy_signal({k: v for k, v in {**GOOD, "ttm_dividend": 50}.items() if k not in ("fcf_coverage", "eps_cagr")})   # 配当ありで、FCFカバーが取れない=取得できず
    miss = {c["key"]: c["missing"] for c in part["categories"]}
    assert miss["stability"] == ["フリーCFの配当カバー"] and miss["quality"] == ["EPSの成長"]


def test_payout_tiers_match_quality_limit():
    from pipeline.scoring import _payout
    got = {po: (_payout({"payout": po}).pts, _payout({"payout": po}).ok) for po in (30, 40, 47, 50, 60, 70, 85, 95)}
    assert got == {30: (5, True), 40: (5, True), 47: (4, True), 50: (4, True),
                   60: (2, False), 70: (2, False), 85: (1, False), 95: (0, False)}   # 50%以下が、「余力あり」
    assert "50%以下で余力あり" in _payout({"payout": 47}).text


def test_timing_and_market_are_separate_viewpoints_and_group_totals_hold():
    from pipeline.scoring import GROUPS, GROUP_NOMINAL
    cat = {c["key"]: c["max"] for c in buy_signal(GOOD)["categories"]}
    assert cat["health"] == 8 and cat["market"] == 4 and cat["stability"] == 18   # 安定性30 = 18 + 8 + 4
    assert sum(cat[c] for c in dict((k, c) for k, _, c in GROUPS)["stability"]) == GROUP_NOMINAL["stability"] == 30
    assert sum(cat[c] for c in dict((k, c) for k, _, c in GROUPS)["value"]) == GROUP_NOMINAL["value"] == 40


def test_pbr_is_cheap_at_one_or_below():
    one, over = _pbr({"pbr": 1.0}), _pbr({"pbr": 1.2})
    assert one.ok and one.pts == one.max_pts and "1倍以下" in one.text
    assert not over.ok and 0 < over.pts < over.max_pts           # 1.5倍以下は、一部だけ評価(割安とは言わない)
    assert _pbr({"pbr": 1.6}).pts == 0 and _pbr({"pbr": 0}) is None


# --- データ信頼度 ---
def test_not_applicable_is_distinguished_from_missing():
    from pipeline.scoring import not_applicable
    assert "金融業" in not_applicable("_equity_ratio", {"is_financial": True})
    assert "無配" in not_applicable("_fcf_coverage", {"ttm_dividend": 0})
    assert "赤字" in not_applicable("_per", {"latest_loss": True})
    assert not_applicable("_fcf_coverage", {"ttm_dividend": 50}) is None       # 配当があるのにFCFが取れない=取得できず(欠損)
    assert not_applicable("_roe", {"is_financial": True}) is None


def test_reliability_full_data_is_high():
    r = buy_signal({**GOOD, "ttm_dividend": 50})["reliability"]
    assert r["level"] == "高" and r["rate"] == 1.0 and r["passed"] and r["missing"] == [] and r["na"] == []


def test_reliability_excludes_not_applicable_from_the_rate():
    m = {k: v for k, v in {**GOOD, "ttm_dividend": 0, "is_financial": True}.items() if k not in ("fcf_coverage", "equity_ratio", "debt_to_equity", "current_ratio")}
    r = buy_signal(m)["reliability"]
    assert {x["name"] for x in r["na"]} == {"フリーCFの配当カバー", "営業CFの配当カバー", "自己資本比率", "有利子負債/自己資本", "流動比率"}
    assert r["missing"] == [] and r["rate"] == 1.0 and r["passed"]       # 対象外は、欠損に数えない。財務のグループも、対象外なので、不足にならない


def test_reliability_low_when_key_group_is_missing_and_caps_the_score():
    full = buy_signal({**GOOD, "ttm_dividend": 50})
    m = {k: v for k, v in {**GOOD, "ttm_dividend": 50}.items()
         if k not in ("per", "pbr", "per_vs_self", "pbr_vs_self", "price_pos", "drawdown_3y")}                 # 株価の割安度の指標が、1つも取れない
    sig = buy_signal(m)
    r = sig["reliability"]
    assert r["level"] == "低" and r["key_missing"] == ["株価の割安度"] and not r["passed"]
    assert sig["score"] < THRESHOLD_BUY and sig["label"] != LABEL_BUY          # 欠損を除いた点が高くても、買い時にしない
    assert full["reliability"]["passed"]


def test_reliability_low_rate_is_not_buy():
    keep = ("yield", "yield_pct_3y", "yield_pct_5y", "yield_percentile", "yield_avg", "yield_years", "nocut_years", "payout", "per", "market_cap", "ttm_dividend", "annual_years")
    sig = buy_signal({k: v for k, v in {**GOOD, "ttm_dividend": 50}.items() if k in keep})
    assert sig["reliability"]["rate"] < MIN_RELIABILITY and not sig["reliability"]["passed"] and sig["score"] < THRESHOLD_BUY


def test_fcf_coverage_prefers_multi_year_and_one_negative_year_is_not_a_cliff():
    from pipeline.scoring import _fcf_coverage
    multi = {"ratio": 1.75, "years": 4, "negative_years": 1, "from": "2022-03-31", "to": "2025-03-31"}
    r = _fcf_coverage({"fcf_coverage": -0.5, "fcf_cover_multi": multi})        # 直近1年はマイナスでも、4期の合計で賄えている
    assert r.pts == 6 and r.ok and "直近4期の合計" in r.text and "マイナスの年が1期" in r.text
    single = _fcf_coverage({"fcf_coverage": -0.5})
    assert single.pts == 0 and "直近1年" in single.text                          # 複数年が取れなければ、これまでどおり
    assert _fcf_coverage({"fcf_cover_multi": {**multi, "ratio": 0.6}}).pts == 0   # 合計でも賄えていなければ、減点


def test_opcf_cover_tiers_and_exclusions():
    from pipeline.scoring import WEIGHTS, _scaled, _opcf_cover, not_applicable
    pts = lambda v: _scaled(_opcf_cover, {"cash_div_cover": v}).pts
    assert pts(3.0) == WEIGHTS["_opcf_cover"] and pts(0.9) == 0                       # 3倍以上で満点、1倍未満は0点
    assert pts(2.0) > pts(1.2) > pts(1.0) > pts(0.9)                                    # 倍率が高いほど、点が高い
    assert _opcf_cover({"cash_div_cover": 5.0}).ok is True and _opcf_cover({"cash_div_cover": 0.8}).ok is False
    assert _opcf_cover({}) is None and _opcf_cover({"cash_div_cover": None}) is None   # 取れなければ、対象外(減点しない)
    assert _opcf_cover({"cash_div_cover": 3.0, "is_financial": True}) is None          # 金融業は、営業CFの見方が違う
    assert "金融業" in not_applicable("_opcf_cover", {"is_financial": True}) and "無配" in not_applicable("_opcf_cover", {"ttm_dividend": 0})
    assert not_applicable("_opcf_cover", {"ttm_dividend": 50}) is None                  # 配当があるのに取れない=取得できず(欠損)


def test_quarterly_trend_is_not_scored():
    q = {"period_end": "2026-09-30", "stale": False, "items": {"op_income": {"kind": "pct", "pct": -50.0}, "net_income": {"kind": "赤字転落", "pct": None}}}
    assert buy_signal({**GOOD, "quarter_yoy": q})["score"] == buy_signal(GOOD)["score"]     # 四半期の前年比は、表示・記録だけで、点数に入れない


def test_sector_relative_rule_with_the_jpx_baseline_uses_lower_tiers():
    """東証の業種平均は、高配当株の中央値より高いので、同じ倍率でも、点を取りにくくする(0.6倍以下で満点、0.8倍以下でOK)"""
    def rule(m):
        return next(r for r in buy_signal(m)["reasons"] if "業種平均比" in r["text"] or "同業中央値比" in r["text"])
    peers = {**GOOD, "per_vs_sector": 0.7, "pbr_vs_sector": 0.7, "per_sector_src": "同業", "pbr_sector_src": "同業"}
    jpx = {**peers, "per_sector_src": "東証", "pbr_sector_src": "東証"}
    a, b = rule(peers), rule(jpx)
    assert "同業中央値比" in a["text"] and "業種平均比" in b["text"]
    assert a["pts"] == a["max"] and b["pts"] == b["max"] * 3 / 4 and a["ok"] and b["ok"]          # 0.7倍: 同業の中央値なら満点、東証の平均なら、一段下
    r = rule({**jpx, "per_vs_sector": 0.5, "pbr_vs_sector": 0.5})
    assert r["pts"] == r["max"]
    assert not rule({**jpx, "per_vs_sector": 0.9, "pbr_vs_sector": 0.9})["ok"]   # 0.9倍は、東証の平均では、割安とみなさない


def test_high_cut_risk_blocks_buy_but_keeps_raw_score():
    """減配リスクが「高」なら、点数に上限(69)を掛け、「買い時」にしない。素点は変えない。低・中・判定不可・指定なしは、そのまま"""
    base = buy_signal(GOOD)
    assert base["label"] == "買い時" and not base["cut_risk_gate"]["limited"]
    for lv in ("低", "中", "判定不可", None):
        sig = buy_signal(GOOD, lv)
        assert sig["score"] == base["score"] and sig["label"] == "買い時" and not sig["cut_risk_gate"]["limited"]
    hi = buy_signal(GOOD, "高")
    assert hi["cut_risk_gate"]["limited"] and hi["raw_score"] == base["raw_score"] and hi["raw_score"] > WARNING_CAP
    assert hi["score"] == WARNING_CAP and hi["label"] == "検討"
    low_raw = buy_signal({"nocut_years": 5, "increase_years": 1}, "高")      # 素点が上限より低ければ、点数は動かない
    assert low_raw["score"] == low_raw["raw_score"] < WARNING_CAP


def test_growth_parts_split_the_growth_group_without_moving_any_score():
    from pipeline.scoring import GROWTH_PARTS, WEIGHTS, GROUP_NOMINAL
    # 内訳の7つのルールは、成長性の配点(30)と、ちょうど同じ(内訳を足しても、引いても、点は動かない)
    assert sum(WEIGHTS[n] for _, _, names in GROWTH_PARTS for n in names) == GROUP_NOMINAL["growth"]
    sig = buy_signal(GOOD)
    parts = {p["key"]: p for p in sig["growth_parts"]}
    assert set(parts) == {"outlook", "quality"}
    assert all(p["score"] is None or 0 <= p["score"] <= 100 for p in parts.values())
    from pipeline.scoring import OUTLOOK_RULES, part_score
    assert part_score({}, OUTLOOK_RULES) == (None, 0.0)                    # 1つも使えなければ、点は出さない
    one = OUTLOOK_RULES[0]
    assert part_score({one: WEIGHTS[one] / 2}, OUTLOOK_RULES) == (50, round(WEIGHTS[one] / 17, 2))   # 取れたルールの満点で割る(欠損で不利にしない)
