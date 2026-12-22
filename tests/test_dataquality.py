from datetime import date

from pipeline.dataquality import data_quality, spikes

TODAY = date(2026, 12, 21)


def _m(**kw):
    m = {"per": 15, "pbr": 1.2, "roe": 10, "equity_ratio": 50, "payout": 40, "eps": 100, "revenue_growth": 3, "quarter_yoy": {"items": {}},
         "fcf": 10, "cash_div_cover": 2, "annual_years": 20, "price_date": "2026-12-21", "financial_end": "2026-03-31", "ttm_dividend": 50}
    m.update(kw)
    return m


def _ann(*vals, start=2005):
    return {start + i: v for i, v in enumerate(vals)}


def test_clean_is_good():
    q = data_quality(_m(), _ann(*range(10, 30)), {}, {}, TODAY)
    assert q["level"] == "良好" and q["warns"] == 0 and q["items"] == []


def test_missing_items_listed_and_level():
    q = data_quality(_m(per=None, pbr=None, roe=None), _ann(*range(10, 30)), {}, {}, TODAY)
    assert q["level"] == "注意" and q["missing"] == 3
    q5 = data_quality(_m(per=None, pbr=None, roe=None, equity_ratio=None, payout=None), _ann(*range(10, 30)), {}, {}, TODAY)
    assert q5["level"] == "不足"


def test_loss_does_not_count_per_and_eps_as_missing():
    q = data_quality(_m(per=None, eps=None, latest_loss=True), _ann(*range(10, 30)), {}, {}, TODAY)
    assert q["missing"] == 0


def test_financial_skips_fcf():
    q = data_quality(_m(fcf=None, cash_div_cover=None, is_financial=True), _ann(*range(10, 30)), {}, {}, TODAY)
    assert q["missing"] == 0


def test_short_history():
    assert data_quality(_m(annual_years=3), _ann(10, 11, 12), {}, {}, TODAY)["level"] == "注意"
    assert data_quality(_m(annual_years=2), _ann(10, 11), {}, {}, TODAY)["level"] == "不足"
    q = data_quality(_m(annual_years=8), _ann(*range(10, 18)), {}, {}, TODAY)
    assert q["level"] == "良好" and q["items"][0]["id"] == "short_hist" and q["items"][0]["sev"] == "info"


def test_spike_is_found_only_with_both_neighbors():
    assert spikes(_ann(10, 11, 30, 12, 13)) == [(2007, 30 / 12)]
    assert spikes(_ann(10, 11, 12, 13, 30)) == []      # 最後の年は、前後がそろわない


def test_spike_before_latest_cut_is_warn_old_one_is_info():
    # 2007の特別配当 → 2008が減配(直近の減配 = 2008)。そのあとは増配
    a = _ann(10, 11, 30, 12, 13, 14, 15)
    q = data_quality(_m(), a, {}, {}, TODAY)
    assert [i["id"] for i in q["items"]] == ["spike"] and q["level"] == "注意"
    # 古い特別配当(2007)の翌年の減配のあと、さらに新しい減配がある → 古い方は参考
    b = _ann(10, 11, 30, 12, 13, 14, 15, 14, 16)
    q2 = data_quality(_m(), b, {}, {}, TODAY)
    ids = [i["id"] for i in q2["items"]]
    assert "spike_old" in ids and "spike" not in ids


def test_yahoo_drift():
    q = data_quality(_m(ttm_dividend=49), _ann(*range(10, 30)), {}, {"v": {"ttm_dividend_yahoo": 71}}, TODAY)
    assert any(i["id"] == "drift" for i in q["items"])
    q2 = data_quality(_m(ttm_dividend=70), _ann(*range(10, 30)), {}, {"v": {"ttm_dividend_yahoo": 71}}, TODAY)
    assert not any(i["id"] == "drift" for i in q2["items"])


def test_stale_data():
    q = data_quality(_m(price_date="2026-12-01", financial_end="2025-03-31"), _ann(*range(10, 30)), {}, {}, TODAY)
    ids = {i["id"] for i in q["items"]}
    assert {"stale_price", "stale_fin"} <= ids and q["level"] == "不足"


def test_dividend_check_notes_are_info():
    chk = {"skipped": [{"year": 2019, "kind": "回数が多い"}], "dropped": 2000, "note": "決算期を変更"}
    q = data_quality(_m(), _ann(*range(10, 30)), chk, {}, TODAY)
    assert [i["id"] for i in q["items"]] == ["skipped", "dropped", "note"] and all(i["sev"] == "info" for i in q["items"]) and q["level"] == "良好"


def test_split_day_fix_is_listed_as_info_and_does_not_change_the_level():
    q = data_quality(_m(), _ann(*range(10, 30)), {}, {}, TODAY, [["2026-11-27", 90.0, 30.0, 3.0]])
    assert [i["id"] for i in q["items"]] == ["split_div"] and q["items"][0]["sev"] == "info"
    assert "90円" in q["items"][0]["text"] and "30円" in q["items"][0]["text"]
    assert q["level"] == "良好" and q["warns"] == 0
