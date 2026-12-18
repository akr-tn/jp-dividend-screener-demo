from pipeline.checklist import build_checklist, trend_up


def bal(i, **kw):
    base = {"period_end": f"202{i}-03-31", "equity": 1000.0 + 100 * i, "shares": 10.0, "assets": 2000.0,
            "retained": 900.0, "cash": 300.0 + 20 * i, "cur_assets": 1200.0, "liabilities": 500.0, "invest": 100.0}
    return {**base, **kw}


def fin(i, **kw):
    base = {"period_end": f"202{i}-03-31", "revenue": 1000.0 + 50 * i, "net_income": 100.0 + 10 * i, "eps": None}
    return {**base, **kw}


M = {"yield": 4.2, "pbr": 0.9, "nocut_years": 12, "op_margin": 12.0, "equity_ratio": 55.0, "current_ratio": 2.4, "ttm_dividend": 10.0}


def raw(**kw):
    base = {"policy": "累進配当", "financials": [fin(i) for i in range(1, 5)], "balance": [bal(i) for i in range(1, 5)],
            "fundamentals": {"shares": 10.0}}
    return {**base, **kw}


def test_trend_needs_enough_points_and_rising_line():
    assert trend_up([1, 2, 3, 4]) is True
    assert trend_up([4, 3, 2, 1]) is False
    assert trend_up([1, 5, 2, 4]) is True            # 凸凹があっても、全体が上向きなら上昇
    assert trend_up([1, 2]) is None                  # 2期では、傾向と言えない
    assert trend_up([1, None, 2, None]) is None


def test_all_ten_pass_for_a_model_company():
    c = build_checklist(raw(), M)
    assert [x["n"] for x in c] == list(range(1, 11))
    assert all(x["ok"] is True for x in c), [(x["n"], x["value"]) for x in c if x["ok"] is not True]


def test_each_threshold_flips_its_item():
    c = {x["n"]: x for x in build_checklist(raw(), {**M, "yield": 3.7, "pbr": 1.6, "op_margin": 9.9, "equity_ratio": 49, "current_ratio": 1.99})}
    assert [c[n]["ok"] for n in (1, 2, 6, 8, 9)] == [False] * 5
    assert build_checklist(raw(), {**M, "pbr": 0.4})[1]["ok"] is False and "警戒" in build_checklist(raw(), {**M, "pbr": 0.4})[1]["note"]


def test_policy_item_needs_a_memo_and_long_nocut():
    assert build_checklist(raw(policy=""), M)[2]["ok"] is None          # メモなしは、判定できない(×にしない)
    assert build_checklist(raw(), {**M, "nocut_years": 9})[2]["ok"] is False


def test_dividend_cover_uses_retained_earnings_and_net_cash():
    ok = build_checklist(raw(), M)[3]
    assert ok["ok"] is True and "剰余金" in ok["value"]                  # 900÷100=9年、(1200+70-500)÷100=7.7年
    low = build_checklist(raw(balance=[bal(i, liabilities=1190.0) for i in range(1, 5)]), M)[3]
    assert low["ok"] is False                                              # 修正ネットキャッシュが足りない
    assert build_checklist(raw(balance=[bal(i, retained=None) for i in range(1, 5)]), M)[3]["ok"] is None


def test_trend_items_and_cash_ratio():
    down = raw(financials=[fin(i, revenue=2000.0 - 100 * i) for i in range(1, 5)])
    assert build_checklist(down, M)[4]["ok"] is False
    c = build_checklist(raw(balance=[bal(i, cash=400.0 - 40 * i) for i in range(1, 5)]), M)[9]
    assert c["ok"] is False and "↓" in c["value"]                          # 割合は高いが、下がっている
    assert build_checklist(raw(balance=[bal(i, cash=100.0) for i in range(1, 5)]), M)[9]["ok"] is False   # 5%


def test_missing_data_is_not_counted_as_failed():
    c = build_checklist({"policy": "", "financials": [], "balance": [], "fundamentals": {}}, {"nocut_years": 0})
    assert [x["ok"] for x in c] == [None] * 10


def test_policy_item_shows_the_kind_and_target():
    c = build_checklist(raw(policy_type="配当性向目標", policy_target="配当性向30%以上"), M)[2]
    assert c["value"].startswith("配当性向目標・非減配") and c["note"] == "目標: 配当性向30%以上"
    c = build_checklist(raw(policy_type="累進配当"), M)[2]
    assert c["value"].startswith("累進配当・") and c["note"] == ""            # 目標がなければ、注記は出さない
    assert build_checklist(raw(), M)[2]["value"].startswith("方針あり・")     # policy_type がなくても、文章があれば、「方針あり」と出す
