import pytest
from datetime import date, timedelta

from pipeline.metrics import (annual_dividends, build, change_info, quarter_yoy, deviation_score, drawdown_from_high, pbr_history, per_history, price_on,
                              price_position, rsi, streaks, ttm_at, vs_history, window_percentile, yield_history)

TODAY = date(2026, 6, 15)


def divs(*pairs):
    return [(f"{y}-{m:02d}-20", a) for y, m, a in pairs]


def test_annual_dividends_excludes_current_year():
    d = divs((2024, 3, 10), (2024, 9, 10), (2025, 3, 12), (2026, 3, 15))
    assert annual_dividends(d, TODAY) == {2024: 20, 2025: 12}


def test_history_truncated_only_when_dividends_do_not_go_back_before_prices():
    from pipeline.metrics import history_truncated
    prices = [("2015-06-01", 100.0), ("2026-06-01", 200.0)]
    assert history_truncated([("2015-09-29", 5.0)], prices) is True       # 株価の始まりと同じ頃から → 切られている
    assert history_truncated([("2014-12-30", 5.0), ("2015-09-29", 5.0)], prices) is True    # 1年未満さかのぼるだけ
    assert history_truncated([("2010-03-30", 3.0), ("2015-09-29", 5.0)], prices) is False   # 株価の始まりより5年前まで → 全期間
    assert history_truncated([], prices) is False and history_truncated([("2015-09-29", 5.0)], []) is False


def test_build_does_not_count_the_partial_oldest_year():
    # 履歴が切られている(配当が、株価の始まりから)ときは、いちばん古い期の途中までの配当を、増配の基準にしない
    prices = [(f"{y}-{m:02d}-15", 1000.0) for y in range(2015, 2027) for m in range(1, 13) if (y, m) <= (2026, 6)]
    cut = [("2015-09-29", 5.0)] + [(f"{y}-03-30", 20.0 + 2 * (y - 2016)) for y in range(2016, 2027) if y <= 2026]   # 2015年は途中からの1回分だけ
    base = {"code": "0000", "name": "t", "prices": prices, "dividends": cut, "fundamentals": {}, "financials": []}
    today = date(2026, 6, 20)
    inc_cut = build(base, today=today)["metrics"]["increase_years"]
    full = [("2005-03-30", 3.0), ("2005-09-29", 3.0)] + cut     # 全期間を取れている(株価の始まりより10年前から)
    inc_full = build({**base, "dividends": full}, today=today)["metrics"]["increase_years"]
    assert inc_full - inc_cut == 1       # 全期間なら、増配の基準になる年も数える。切られているときは、その1年分を数えない


def test_streaks_increase_and_nocut():
    assert streaks({2021: 10, 2022: 12, 2023: 12, 2024: 14, 2025: 16}) == (2, 4)


def test_streaks_stop_at_cut():
    # 2025=2024(増配ではない)→増配0年 / 2023の減配で非減配は2年(2024, 2025)
    assert streaks({2022: 10, 2023: 8, 2024: 9, 2025: 9}) == (0, 2)


def test_streaks_gap_year_breaks_streak():
    assert streaks({2020: 10, 2023: 20, 2024: 22}) == (1, 1)


def test_ttm_window():
    d = [("2025-06-14", 5.0), ("2025-09-16", 7.0), ("2026-03-15", 11.0)]  # 1つ目は365日より前(年2回の配当)
    assert ttm_at(d, TODAY) == 18  # 2025-09-16 と 2026-03-15 のみ


def test_ttm_drops_last_years_same_slot_when_the_dates_drift():
    """配当の日は毎年数日ずれる。新しい配当が出た日に、1年前の同じ回の分が窓の端に残って、5回分(N+1回)にならない。"""
    q = [("2025-12-22", 0.5), ("2026-03-23", 0.5), ("2026-06-22", 0.5), ("2026-09-21", 0.5), ("2026-12-21", 0.5),
         ("2024-12-23", 0.5), ("2025-03-24", 0.5), ("2025-06-23", 0.5), ("2025-09-22", 0.5)]
    assert ttm_at(q, date(2026, 12, 21)) == pytest.approx(2.0)      # 5回ではなく、4回分(2025-12-22 は、窓の端=1年前の同じ回)
    assert ttm_at(q, date(2026, 12, 20)) == pytest.approx(2.0)      # 前日(新しい配当の前)も、4回分
    assert ttm_at(q, date(2026, 12, 22)) == pytest.approx(2.0)      # 翌日(1年前の分が窓から出る)も、4回分
    # 年1回・年2回・月次でも、同じ
    assert ttm_at([("2023-12-25", 3.0), ("2024-12-24", 3.0), ("2025-12-22", 3.0)], date(2025, 12, 22)) == pytest.approx(3.0)   # 年1回: 2024-12-24 は、1年前の同じ回
    a = [("2024-06-20", 4.0), ("2024-12-20", 4.0), ("2025-06-20", 4.0), ("2025-12-20", 4.0), ("2026-06-19", 4.0), ("2026-12-18", 4.0)]
    assert ttm_at(a, date(2026, 12, 18)) == pytest.approx(8.0)      # 年2回: 2025-12-20 は、1年前の同じ回
    m = [(f"{y}-{mo:02d}-{day}", 1.0) for y in (2025, 2026) for mo, day in [(1, 28), (2, 27), (3, 28), (4, 28), (5, 28), (6, 26), (7, 29), (8, 28), (9, 28), (10, 28), (11, 27), (12, 28)]]
    assert ttm_at(m, date(2026, 12, 28)) == pytest.approx(12.0)     # 月次: 13回ではなく12回


def test_ttm_keeps_special_dividend_inside_the_window():
    """窓の途中にある特別配当は、数える(端の重複だけを外す)。"""
    d = [("2025-06-20", 1.0), ("2025-09-20", 1.0), ("2025-12-20", 1.0), ("2026-03-20", 1.0), ("2026-06-19", 1.0), ("2025-11-05", 5.0)]
    assert ttm_at(d, date(2026, 6, 19)) == pytest.approx(9.0)       # 端の 2025-06-20 は外し、特別配当 5.0 は残す
    assert ttm_at(d, date(2026, 6, 10)) == pytest.approx(9.0)       # 次の回(2026-06-19)がまだ来ていないので、端の 2025-06-20 も数える(特別配当で、回数が5回でも)


def test_ttm_does_nothing_with_fewer_than_three_payments():
    assert ttm_at([("2025-12-22", 1.0), ("2026-12-21", 1.0)], date(2026, 12, 21)) == pytest.approx(2.0)   # 回数が分からない(開始から日が浅い)ので、外さない


def test_yield_history_has_no_spike_on_drifting_dates():
    from datetime import timedelta
    d0 = date(2024, 1, 1)
    prices = [((d0 + timedelta(days=i)).isoformat(), 100.0) for i in range(0, 890) if (d0 + timedelta(days=i)).weekday() < 5]   # 〜2026-06-09(次の配当の前)
    dv = [("2024-03-22", 0.5), ("2024-06-24", 0.5), ("2024-09-23", 0.5), ("2024-12-23", 0.5),
          ("2025-03-24", 0.5), ("2025-06-23", 0.5), ("2025-09-22", 0.5), ("2025-12-22", 0.5), ("2026-03-23", 0.5)]
    ys = yield_history(prices, dv, years=3, freq="day")
    vals = [v for d, v in ys if d >= "2025-03-25"]                       # 4回分がそろってから
    assert max(vals) == pytest.approx(2.0) and min(vals) == pytest.approx(2.0)      # ずっと 2.0%(5回分の 2.5% の尖りが出ない)


def test_yield_history_monthly():
    prices = [(f"2026-{m:02d}-{day:02d}", 1000.0) for m in range(1, 7) for day in (10, 28)]
    ys = yield_history(prices, [("2026-01-20", 40.0)], years=0)
    assert ys and all(abs(v - 4.0) < 1e-9 for _, v in ys)


def test_yield_history_covers_ten_years():
    from pipeline.metrics import YIELD_YEARS
    prices = [(f"{y}-{m:02d}-15", 1000.0) for y in range(2014, 2027) for m in range(1, 13) if (y, m) <= (2026, 6)]
    dv = divs(*[(y, m, 15.0) for y in range(2014, 2027) for m in (3, 9) if (y, m) <= (2026, 6)])
    ys = yield_history(prices, dv)
    assert YIELD_YEARS == 10
    assert 118 <= len(ys) <= 122            # 約10年分の月末
    assert ys[0][0] < "2016-09-01"


def test_build_reports_span_and_keeps_chart_short():
    prices = [(f"{y}-{m:02d}-{d:02d}", 1000.0) for y in range(2015, 2027) for m in range(1, 13) for d in (5, 25)
              if (y, m) <= (2026, 6)]
    dv = divs(*[(y, mth, 15) for y in range(2014, 2027) for mth in (3, 9) if (y, mth) <= (2026, 6)])
    s = build({"code": "0000", "name": "t", "prices": prices, "dividends": dv,
               "fundamentals": {}, "financials": []}, today=TODAY)
    assert 9 <= s["metrics"]["yield_years"] <= 10
    assert s["metrics"]["yield_avg"] is not None
    assert s["yield_history"][0][0] < "2017-01-01"                 # 利回り推移は約10年
    assert s["price_history"][0][0] >= "2020-06-01"                # 株価チャートは直近6年だけ


def test_build_end_to_end():
    prices = [(f"{y}-{m:02d}-{day:02d}", 1000.0) for y in range(2021, 2027)
              for m in range(1, 13) for day in (5, 25) if (y, m) <= (2026, 6)]
    dv = divs(*[(y, mth, 10 + y - 2020) for y in range(2020, 2027) for mth in (3, 9) if (y, mth) <= (2026, 6)])
    raw = {"code": "0000", "name": "t", "prices": prices, "dividends": dv,
           "fundamentals": {"per": 10, "pbr": 1.0, "payout": 40}, "financials": []}
    s = build(raw, today=TODAY)
    assert s["metrics"]["price_date"] == prices[-1][0] == "2026-06-25"   # 株価の時点=最後の価格の日付
    assert s["metrics"]["increase_years"] >= 4
    assert s["metrics"]["yield"] is not None and s["metrics"]["yield"] > 0
    assert 0 <= s["signal"]["score"] <= 100
    assert s["signal"]["label"] in ("買い時", "検討", "様子見", "見送り")


def test_dividend_cagr():
    from pipeline.metrics import dividend_cagr
    ann = {2020: 100, 2021: 110, 2022: 121, 2023: 133.1, 2024: 146.41, 2025: 161.051}
    assert abs(dividend_cagr(ann) - 10.0) < 0.01
    assert dividend_cagr({2024: 10, 2025: 12}) is None  # 期間不足
    assert dividend_cagr({2019: 0, 2020: 5, 2021: 6, 2022: 7, 2023: 8, 2024: 9}) is not None


def test_earnings_flags():
    from pipeline.metrics import earnings_flags
    fin = lambda *v: [{"net_income": x} for x in v]
    assert earnings_flags(fin(1, 2, 3)) == (True, False)
    assert earnings_flags(fin(1, -2, 3)) == (False, False)
    assert earnings_flags(fin(1, 2, -3)) == (False, True)
    assert earnings_flags(fin(1, 2)) == (None, None)


def test_volatility():
    from pipeline.metrics import volatility
    flat = [(f"2026-01-{i % 28 + 1:02d}", 100.0) for i in range(120)]
    assert volatility(flat) == 0.0
    zig = [(f"d{i}", 100.0 if i % 2 else 102.0) for i in range(120)]
    assert volatility(zig) > 20
    assert volatility(flat[:30]) is None  # データ不足


def test_fcf_coverage_multi_sums_over_years_and_survives_one_bad_year():
    from pipeline.metrics import fcf_coverage_multi
    cf = [{"period_end": f"{y}-03-31", "fcf": f, "div_paid": 100.0}
          for y, f in ((2022, 300.0), (2023, -50.0), (2024, 250.0), (2025, 200.0))]
    r = fcf_coverage_multi(cf)
    assert r["ratio"] == 1.75 and r["years"] == 4 and r["negative_years"] == 1     # (300-50+250+200)÷400
    assert (r["from"], r["to"]) == ("2022-03-31", "2025-03-31")


def test_fcf_coverage_multi_falls_back_to_opcf_plus_capex_and_needs_three_years():
    from pipeline.metrics import fcf_coverage_multi
    cf = [{"period_end": f"{y}-03-31", "fcf": None, "op_cf": 200.0, "capex": -50.0, "div_paid": 100.0} for y in (2023, 2024, 2025)]
    assert fcf_coverage_multi(cf)["ratio"] == 1.5                # フリーCFがなければ、営業CF + 設備投資(負)
    assert fcf_coverage_multi(cf[:2]) is None                    # 2期しかなければ、複数年では見ない
    assert fcf_coverage_multi([{**r, "div_paid": None} for r in cf]) is None   # 配当を払っていない(または不明)なら見ない
    assert fcf_coverage_multi(None) is None


def test_fcf_coverage():
    from pipeline.metrics import fcf_coverage
    assert fcf_coverage(2e9, 20, 1e8) == 1.0   # 配当総額 20円 × 1億株 = 20億円
    assert fcf_coverage(-1e9, 20, 1e8) == -0.5
    assert fcf_coverage(None, 20, 1e8) is None
    assert fcf_coverage(1e9, 0, 1e8) is None


def test_quantile():
    from pipeline.metrics import quantile
    assert quantile([], 0.7) is None
    assert quantile([5], 0.7) == 5
    assert quantile([1, 2, 3, 4, 5], 0.5) == 3
    assert abs(quantile([1, 2, 3, 4, 5], 0.7) - 3.8) < 1e-9   # 位置 0.7*(5-1)=2.8 → 3 と 4 の間


def test_buy_line():
    from pipeline.metrics import buy_line
    ys = [2.0 + i * 0.1 for i in range(60)]   # 2.0〜7.9%。上位20%ライン(80パーセンタイル)は 6.72%
    y, target, to_buy = buy_line(ys, ttm_dividend=60.0, price=1000.0)
    assert abs(y - 6.72) < 0.01
    assert target == round(60.0 / (y / 100), 1)
    assert to_buy == round((1 - target / 1000.0) * 100, 1) and to_buy > 0   # 株価が目標より高い=まだ下がる必要あり
    # 株価が目標を下回っていれば 0 以下(買い時圏)
    assert buy_line(ys, 60.0, 800.0)[2] <= 0


def test_buy_line_needs_enough_history_and_dividend():
    from pipeline.metrics import buy_line
    assert buy_line([3.0] * 23, 30.0, 1000.0) == (None, None, None)   # 24ヶ月未満
    assert buy_line([3.0] * 60, 0, 1000.0) == (None, None, None)      # 配当なし
    assert buy_line([3.0] * 60, 30.0, None) == (None, None, None)


def _px(n, start=100.0, step=1.0, end=TODAY):
    """n営業日分の(日付, 株価)。日付は end から遡って1日ずつ。"""
    from datetime import timedelta
    return [((end - timedelta(days=n - 1 - i)).isoformat(), start + step * i) for i in range(n)]


def test_price_on_uses_latest_price_on_or_before():
    p = [("2024-03-28", 10.0), ("2024-04-02", 12.0)]
    assert price_on(p, "2024-03-31") == 10.0 and price_on(p, "2024-04-02") == 12.0 and price_on(p, "2024-01-01") is None


def test_per_history_skips_non_positive_eps_and_missing_prices():
    prices = [("2023-03-30", 1000.0), ("2024-03-29", 1500.0)]
    fin = [{"period_end": "2023-03-31", "eps": 100.0}, {"period_end": "2024-03-31", "eps": 100.0},
           {"period_end": "2022-03-31", "eps": 100.0},      # この日以前の株価がない
           {"period_end": "2024-03-31", "eps": -5.0}]       # 赤字
    assert per_history(prices, fin) == [10.0, 15.0]


def test_pbr_history_uses_book_value_per_share():
    prices = [("2023-03-30", 1000.0)]
    assert pbr_history(prices, [{"period_end": "2023-03-31", "equity": 5e11, "shares": 1e9},
                                 {"period_end": "2023-03-31", "equity": None, "shares": 1e9}]) == [2.0]


def test_vs_history_needs_three_points():
    assert vs_history(10.0, [10.0, 20.0]) == (None, None, 2)
    ratio, med, n = vs_history(10.0, [10.0, 20.0, 40.0])
    assert (ratio, med, n) == (0.5, 20.0, 3)
    assert vs_history(None, [1, 2, 3])[0] is None and vs_history(-3.0, [1, 2, 3])[0] is None


def test_window_percentile_requires_enough_points():
    vals = list(range(1, 61))
    assert window_percentile(vals, 36, 60) == 100 and window_percentile(vals, 36, 25) == 3   # 直近36点は25〜60(最安の1点=3%)
    assert window_percentile(vals[:20], 36, 10) is None


def test_price_position_and_drawdown():
    up = _px(300, 100, 1)                      # ずっと上昇: 今が最高値
    assert price_position(up) == 100 and drawdown_from_high(up) == 0.0
    down = _px(300, 400, -1)                   # ずっと下落: 今が最安値
    assert price_position(down) == 0 and drawdown_from_high(down) == round((101 / 400 - 1) * 100, 1)
    assert price_position(_px(100)) is None and drawdown_from_high(_px(50)) is None   # 期間不足


def test_rsi_extremes():
    assert rsi(_px(30, 100, 1)) == 100.0 and rsi(_px(30, 200, -1)) == 0.0
    assert rsi(_px(10)) is None


def test_deviation_score():
    vals = [2.0, 3.0, 4.0, 5.0, 6.0] * 6                      # 30点。平均4、標準偏差√2
    assert deviation_score(vals, 4.0) == 50.0                   # 平均ちょうどが50
    assert deviation_score(vals, 4.0 + 2 ** 0.5) == 60.0        # 標準偏差1つ分高いと60
    assert deviation_score(vals, 4.0 - 2 * 2 ** 0.5) == 30.0    # 2つ分低いと30
    assert deviation_score(vals[:10], 4.0) is None              # 点数不足(24点未満)
    assert deviation_score([3.0] * 30, 3.5) is None             # ばらつきなし
    assert deviation_score(vals, None) is None


def test_build_reports_yield_deviation():
    from pipeline import sample
    stock = build(sample.gen("8058", "", TODAY), TODAY)
    assert stock["metrics"]["yield_dev"] is not None and 0 <= stock["metrics"]["yield_dev"] <= 100


def test_quality_criteria_defaults_and_overrides():
    from pipeline.config import quality_criteria
    base = {"min_nocut_years": 10, "min_increase_years": 3, "min_yield": 3.0, "max_payout": 50.0, "min_roe": 10.0,
            "min_market_cap_oku": 1000.0, "min_turnover_man": 10000.0}
    assert quality_criteria() == base
    assert quality_criteria({"enabled": True, "min_nocut_years": 7, "max_stocks": 5}) == {**base, "min_nocut_years": 7}
    assert quality_criteria({"max_payout": 60, "min_roe": 8}) == {**base, "max_payout": 60.0, "min_roe": 8.0}


def test_is_quality_needs_both_streaks_and_no_warnings():
    from pipeline.metrics import is_quality
    assert is_quality(10, 3, []) and is_quality(15, 8, [])
    assert not is_quality(9, 5, []) and not is_quality(12, 2, [])        # どちらかが基準未満
    assert not is_quality(12, 5, ["配当性向が120%と100%超"])               # 警告があれば優良にしない
    assert is_quality(7, 1, [], {"min_nocut_years": 7, "min_increase_years": 1})   # 基準は設定で変えられる


def test_is_quality_payout_and_roe_limits():
    from pipeline.metrics import is_quality
    ok = dict(nocut=12, inc=5, warnings=[])
    assert is_quality(**ok, payout=50, roe=10)                   # ちょうど基準は含む
    assert not is_quality(**ok, payout=50.1, roe=12)             # 配当性向が高すぎる
    assert not is_quality(**ok, payout=40, roe=9.9)              # ROEが低い
    assert not is_quality(**ok, payout=40, roe=-8.5)             # 赤字
    assert is_quality(**ok, payout=None, roe=None)               # 値が取れなければ、この条件では除かない
    assert is_quality(**ok, payout=70, roe=12, cfg={"max_payout": 75})   # 設定で変えられる


def test_is_quality_min_yield():
    from pipeline.metrics import is_quality
    ok = dict(nocut=12, inc=5, warnings=[])
    assert is_quality(**ok, yield_pct=3.0)                     # ちょうど基準は含む
    assert not is_quality(**ok, yield_pct=2.9)                 # 利回りが低い優良は、その後のリターンが弱かったため、優良にしない
    assert is_quality(**ok, yield_pct=None)                    # 取れなければ、除かない
    assert is_quality(**ok, yield_pct=2.0, cfg={"min_yield": 1.5})   # 設定で変えられる


def test_is_quality_liquidity_limits():
    from pipeline.metrics import is_quality
    ok = dict(nocut=12, inc=5, warnings=[])
    assert is_quality(**ok, market_cap=1000e8, turnover=1e8)           # ちょうど基準は含む
    assert not is_quality(**ok, market_cap=999e8, turnover=1e9)          # 時価総額が小さい
    assert not is_quality(**ok, market_cap=1e12, turnover=9999e4)        # 売買代金が少ない
    assert is_quality(**ok, market_cap=None, turnover=None)              # 取れなければ除かない
    assert is_quality(**ok, market_cap=100e8, turnover=1e6, cfg={"min_market_cap_oku": 50, "min_turnover_man": 100})


def test_fiscal_month_and_annual_dividends_by_fiscal_year():
    from pipeline.metrics import annual_dividends, fiscal_month, streaks
    assert fiscal_month([]) == 12 and fiscal_month(None) == 12
    assert fiscal_month([{"period_end": "2025-03-31"}, {"period_end": "2024-03-31"}, {"period_end": "2023-06-30"}]) == 3
    # KDDI型: 3月と9月に払う。増配は毎年あるが、暦年の合計は横ばいの年ができる(2020→2021、2023→2024)
    divs = [("2019-09-27", 27.5), ("2020-03-30", 30), ("2020-09-29", 30), ("2021-03-30", 30), ("2021-09-29", 30),
            ("2022-03-30", 32.5), ("2022-09-29", 32.5), ("2023-03-30", 35), ("2023-09-28", 35), ("2024-03-28", 35),
            ("2024-09-27", 35), ("2025-03-28", 37.5), ("2025-09-29", 40), ("2026-03-30", 40), ("2026-09-29", 42)]
    today = date(2026, 12, 9)
    cal = annual_dividends(divs, today)                           # 暦年: 2026年(当年)は除く
    assert cal[2020] == cal[2021] == 60 and cal[2023] == cal[2024] == 70
    assert streaks(cal) == (1, 6)                                 # 2024が横ばいで、連続増配が1年に見える
    fy = annual_dividends(divs, today, 3)                         # 3月決算: 9月+翌年3月が1期
    assert fy == {2020: 57.5, 2021: 60, 2022: 62.5, 2023: 67.5, 2024: 70, 2025: 72.5, 2026: 80}
    assert streaks(fy) == (6, 6)                                  # 毎期増配。2026年9月の配当は未確定の期(2027年3月期)なので除く
    assert 2027 not in fy


def test_annual_dividends_excludes_unfinished_fiscal_year():
    from pipeline.metrics import annual_dividends
    # 3月決算: 2024-09〜2025-03 が2025年3月期、2025-09〜2026-03 が2026年3月期
    divs = [("2024-09-27", 8), ("2025-03-28", 10), ("2025-09-29", 10), ("2026-03-30", 12)]
    assert annual_dividends(divs, date(2026, 3, 30), 3) == {2025: 18}                # 2026年3月期は、期末日(3/31)前で未確定
    assert annual_dividends(divs, date(2026, 4, 1), 3) == {2025: 18, 2026: 22}       # 終わった期は入れる
    assert annual_dividends([("2026-03-30", 5)], date(2026, 12, 9)) == {}            # 暦年: 当年は除く


def test_build_detail_financials_use_filled_eps():
    from pipeline import sample
    raw = sample.gen("9433", "", TODAY)
    raw["financials"] = [{"year": 2024, "period_end": "2024-03-31", "revenue": 1, "op_income": 1, "net_income": 500.0, "eps": None},
                         {"year": 2025, "period_end": "2025-03-31", "revenue": 1, "op_income": 1, "net_income": 600.0, "eps": 7.0}]
    raw["balance"] = [{"period_end": "2024-03-31", "shares": 100.0}, {"period_end": "2025-03-31", "shares": 100.0}]
    fin = build(raw, TODAY)["financials"]
    assert [f["eps"] for f in fin] == [5.0, 7.0]                      # 詳細の決算表も、補ったEPS(取れない期は 純利益÷株式数)
    assert fin[0].get("eps_calc") is True and "eps_calc" not in fin[1] and "period_end" not in fin[0]
    assert raw["financials"][0]["eps"] is None                        # 元の生データは、変えない


def test_build_counts_streaks_by_fiscal_year():
    from pipeline import sample
    raw = sample.gen("9433", "", TODAY)
    raw["financials"] = [{"year": y, "period_end": f"{y}-03-31", "revenue": 1, "op_income": 1, "net_income": 1, "eps": 1} for y in (2023, 2024, 2025)]
    raw["dividends"] = [(f"{y}-{m:02d}-28", 30 + (y - 2015) * 2.5 + (0 if m == 9 else 1.25)) for y in range(2015, 2027) for m in (3, 9)]
    m = build(raw, TODAY)["metrics"]
    assert m["fy_month"] == 3 and m["increase_years"] >= 10


def test_build_marks_quality_and_dataset_carries_criteria(tmp_path, monkeypatch):
    import json
    from pipeline import config, sample
    raw = sample.gen("8058", "", TODAY)
    stock = build(raw, TODAY)
    m = stock["metrics"]
    assert stock["quality"] == (m["nocut_years"] >= 10 and m["increase_years"] >= 3 and not stock["signal"]["warnings"]
                                and (m["yield"] is None or m["yield"] >= 3) and (m["payout"] is None or m["payout"] <= 50) and (m["roe"] is None or m["roe"] >= 10)
                                and (m["market_cap"] is None or m["market_cap"] >= 1000e8)
                                and (raw["avg_turnover"] is None or raw["avg_turnover"] >= 1e8))
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    config.write_dataset([stock], TODAY, sample=True, failed=[], quality={"min_nocut_years": 8})
    assert json.loads((tmp_path / "stocks.json").read_text())["quality_criteria"] == {
        "min_nocut_years": 8, "min_increase_years": 3, "min_yield": 3.0, "max_payout": 50.0, "min_roe": 10.0,
        "min_market_cap_oku": 1000.0, "min_turnover_man": 10000.0}


def test_yield_cause_separates_dividend_increase_from_price_drop():
    from pipeline.metrics import dividend_change_fy, drop_has_weakness, price_change_1y, yield_cause
    assert yield_cause(12.0, 5.0, -5.0) == "increase"          # 配当が12%増え、株価は下がっていない
    assert yield_cause(0.0, -25.0, -10.0) == "drop"            # 1年で25%下落
    assert yield_cause(0.0, 3.0, -40.0) == "drop"              # 高値から40%下落
    assert yield_cause(0.0, 3.0, -30.0) == "drop"              # 高値から30%下落(境界)
    assert yield_cause(0.0, 3.0, -29.9) is None
    assert yield_cause(12.0, -30.0, -45.0) == "both"           # 増配しているのに、株価が大きく下がった
    assert yield_cause(2.0, -5.0, -10.0) is None               # どちらでもない
    assert yield_cause(None, None, None) is None               # 取れなければ判定しない
    assert yield_cause(10.0, 0.0, 0.0) == "increase" and yield_cause(9.9, 0.0, 0.0) is None   # 10%は含む
    assert yield_cause(0.0, -24.9, -29.9) is None                                              # 基準に届かなければ出さない
    assert dividend_change_fy({2024: 100.0, 2025: 110.0}) == 10.0
    assert dividend_change_fy({2023: 100.0, 2025: 110.0}) is None   # 年が飛んでいれば、判定しない
    assert dividend_change_fy({2025: 110.0}) is None
    assert drop_has_weakness({"latest_loss": True})
    assert drop_has_weakness({"earnings_growth": -30})
    assert drop_has_weakness({"nocut_years": 1, "annual_years": 6})
    assert not drop_has_weakness({"earnings_growth": 5, "nocut_years": 10, "annual_years": 8})
    today = date(2026, 6, 30)
    prices = [[(today - timedelta(days=d)).isoformat(), 100.0 if d > 200 else 70.0] for d in range(400, -1, -1)]
    assert price_change_1y(prices, today) == -30.0
    assert price_change_1y(prices[-200:], today) is None             # 1年分なければ判定しない


def test_equity_ratio_and_eps_growth():
    from pipeline.metrics import equity_ratio, eps_growth
    bal = [{"period_end": "2024-03-31", "equity": 50.0, "assets": 200.0}, {"period_end": "2025-03-31", "equity": 60.0, "assets": 200.0}]
    assert equity_ratio(bal, "化学") == 30.0                                   # 直近の決算
    assert equity_ratio(bal, "銀行業") is None and equity_ratio(bal, "保険業") is None   # 金融業は対象外
    assert equity_ratio([{"period_end": "2025-03-31", "equity": 60.0, "assets": None}], "化学") is None
    assert equity_ratio([], "化学") is None and equity_ratio(None, "化学") is None
    fin = [{"year": 2021, "eps": 100.0}, {"year": 2022, "eps": 110.0}, {"year": 2023, "eps": 121.0}, {"year": 2024, "eps": 133.1}]
    assert eps_growth(fin) == (10.0, 4)                                        # 年10%で成長
    assert eps_growth(fin[:2]) == (None, None)                                 # 3期未満は出さない
    assert eps_growth([{"year": 2021, "eps": -5.0}, {"year": 2022, "eps": 3.0}, {"year": 2023, "eps": 9.0}])[0] is None   # 最初が赤字なら、出さない
    assert eps_growth([{"year": 2021, "eps": 5.0}, {"year": 2022, "eps": 3.0}, {"year": 2023, "eps": -9.0}])[0] is None


def test_with_eps_fills_missing_eps_from_net_income_and_shares():
    from pipeline.metrics import eps_growth, per_history, with_eps
    fin = [{"year": 2022, "period_end": "2022-03-31", "net_income": 1000.0, "eps": None},
           {"year": 2023, "period_end": "2023-03-31", "net_income": 1100.0, "eps": None},
           {"year": 2024, "period_end": "2024-03-31", "net_income": 1210.0, "eps": 12.5},      # 取れている期は、そのまま
           {"year": 2025, "period_end": "2025-03-31", "net_income": None, "eps": None}]          # 純利益がなければ、補えない
    bal = [{"period_end": "2022-03-31", "shares": 100.0}, {"period_end": "2023-03-31", "shares": 100.0},
           {"period_end": "2024-03-31", "shares": 100.0}, {"period_end": "2025-03-31", "shares": 100.0}]
    out = with_eps(fin, bal)
    assert [r["eps"] for r in out] == [10.0, 11.0, 12.5, None]
    assert [bool(r.get("eps_calc")) for r in out] == [True, True, False, False]                # 補った期だけ、印が付く(取れている期・補えない期は付かない)
    assert fin[0]["eps"] is None                                                               # 元のデータは、変えない
    assert eps_growth(out[:3])[0] is not None                                                  # 補ったEPSで、成長率が出る
    far = with_eps([{"year": 2022, "period_end": "2022-03-31", "net_income": 100.0, "eps": None}],
                   [{"period_end": "2022-09-30", "shares": 10.0}])
    assert far[0]["eps"] is None                                                               # 決算期末が離れた株式数は、使わない
    assert with_eps(fin, [])[0]["eps"] is None and with_eps(None, None) == []                  # 株式数がなければ、補えない
    prices = [("2022-03-31", 200.0), ("2023-03-31", 220.0), ("2024-03-31", 250.0)]
    assert len(per_history(prices, out[:3])) == 3                                              # PERの自己履歴も、動く


def test_build_carries_business_profile_and_tolerates_its_absence():
    base = {"code": "0000", "name": "t", "prices": [("2026-06-25", 1000.0)], "dividends": [], "fundamentals": {}, "financials": []}
    s = build({**base, "profile": {"business": " A trading company. ", "industry": "Conglomerates",
                                   "website": "https://example.com", "employees": 1234}}, today=TODAY)
    assert (s["business"], s["industry_en"], s["website"], s["employees"]) == ("A trading company.", "Conglomerates", "https://example.com", 1234)
    old = build(base, today=TODAY)   # 古い取得済みデータには profile が無い
    assert (old["business"], old["industry_en"], old["website"], old["employees"]) == (None, None, None, None)


def test_build_marks_watch_stocks():
    base = {"code": "0000", "name": "t", "prices": [("2026-06-25", 1000.0)], "dividends": [], "fundamentals": {}, "financials": []}
    assert build({**base, "watch": True}, today=TODAY)["watch"] is True
    assert build(base, today=TODAY)["watch"] is False      # 自動選定の銘柄・古い取得済みデータ


def test_weekly_thins_to_every_five_points_and_always_keeps_the_latest():
    from pipeline.metrics import weekly
    assert weekly(list(range(11))) == [0, 5, 10]            # 最新が、5つおきの点に当たる
    assert weekly(list(range(12))) == [0, 5, 10, 11]        # 当たらなければ、最新を足す
    assert weekly([]) == [] and weekly([7]) == [7]


def test_change_info_uses_pct_only_when_both_positive():
    assert change_info(120.0, 100.0) == {"cur": 120.0, "prev": 100.0, "pct": 20.0, "kind": "pct"}
    assert change_info(5.0, -3.0)["kind"] == "黒字転換" and change_info(5.0, -3.0)["pct"] is None
    assert change_info(-1.0, 4.0)["kind"] == "赤字転落"
    assert change_info(-1.0, -4.0)["kind"] == "赤字継続"
    assert change_info(None, 4.0) is None


def test_quarter_yoy_compares_same_quarter_a_year_earlier_and_flags_stale():
    qs = [{"period_end": "2025-06-30", "revenue": 100.0, "op_income": 10.0, "net_income": 5.0},
          {"period_end": "2025-09-30", "revenue": 90.0, "op_income": 9.0, "net_income": 4.0},
          {"period_end": "2026-06-30", "revenue": 110.0, "op_income": None, "net_income": -2.0}]
    y = quarter_yoy(qs, "2026-07-15")
    assert (y["period_end"], y["prev_end"], y["stale"]) == ("2026-06-30", "2025-06-30", False)
    assert y["items"]["revenue"]["pct"] == 10.0
    assert y["items"]["op_income"] is None
    assert y["items"]["net_income"]["kind"] == "赤字転落"
    assert quarter_yoy(qs, "2026-12-15")["stale"] is True      # 最新の四半期が5か月以上前
    assert quarter_yoy(qs[:2], "2026-07-15") is None            # 最新(2025-09)の1年前(2024-09)が無い
    assert quarter_yoy([], "2026-07-15") is None
    assert quarter_yoy([qs[2]], "2026-07-15") is None            # 1年前の同じ四半期が無い


def test_build_tolerates_old_raw_without_quarterly_and_w52_and_does_not_change_score():
    """古い取得データ(四半期・52週のキーが無い)でも落ちない。表示用の追加は、採点を変えない"""
    from pipeline import sample
    raw = sample.gen("8058", "", date(2026, 6, 15))
    full = build(raw, today=date(2026, 6, 15))
    for k in ("w52_high", "w52_low", "beta"):
        raw["fundamentals"].pop(k, None)
    raw.pop("quarterly", None)
    old = build(raw, today=date(2026, 6, 15))
    assert old["metrics"]["w52_pos"] is None and old["metrics"]["quarter_yoy"] is None and old["quarters"] == []
    assert old["signal"]["score"] == full["signal"]["score"] and old["signal"]["label"] == full["signal"]["label"]
    assert full["metrics"]["w52_pos"] is not None and full["metrics"]["quarter_yoy"] is not None


def test_build_puts_forward_dividend_in_list_metrics_too():
    """予想の配当・利回りは、一覧用の指標(metrics)にも入る(一覧で、実績と切り替えて使う)。詳細の extras と、同じ値"""
    prices = [(f"{y}-{m:02d}-{day:02d}", 1000.0) for y in range(2021, 2027) for m in range(1, 13) for day in (5, 25) if (y, m) <= (2026, 6)]
    dv = divs(*[(y, mth, 10 + y - 2020) for y in range(2020, 2027) for mth in (3, 9) if (y, mth) <= (2026, 6)])
    raw = {"code": "0000", "name": "t", "prices": prices, "dividends": dv, "financials": [],
           "fundamentals": {"per": 10, "pbr": 1.0, "payout": 40, "fwd_dps": 40.0}}
    s = build(raw, today=TODAY)
    m, x = s["metrics"], s["extras"]
    assert (m["fwd_dps"], m["fwd_yield"], m["fwd_warn"]) == (x["fwd_dps"], x["fwd_yield"], x["fwd_warn"])
    assert m["fwd_dps"] == 40.0 and m["fwd_yield"] == 4.0   # 40円 ÷ 株価1000円
    raw["fundamentals"] = {"per": 10}   # 予想が取れない銘柄
    s2 = build(raw, today=TODAY)
    assert s2["metrics"]["fwd_dps"] is None and s2["metrics"]["fwd_yield"] is None and s2["metrics"]["fwd_warn"] is False


def test_latest_period_end_picks_the_newest_and_tolerates_missing_rows():
    from pipeline.metrics import latest_period_end
    assert latest_period_end([{"period_end": "2024-03-31"}, {"period_end": None}, {"period_end": "2025-03-31"}, {}]) == "2025-03-31"
    assert latest_period_end(None) is None and latest_period_end([]) is None


def test_roa_uses_latest_net_income_over_total_assets():
    from pipeline.metrics import roa
    raw = {"financials": [{"period_end": "2025-03-31", "net_income": 50.0}, {"period_end": "2026-03-31", "net_income": 80.0}],
           "balance": [{"period_end": "2025-03-31", "assets": 1000.0}, {"period_end": "2026-03-31", "assets": 2000.0}]}
    assert roa(raw) == 4.0                                                       # 直近の決算: 80 ÷ 2000
    raw["financials"][1]["net_income"] = None
    assert roa(raw) == 5.0                                                       # 直近が取れなければ、その前の決算
    assert roa({"financials": [], "balance": []}) is None
    assert roa({"financials": [{"period_end": "2026-03-31", "net_income": 1.0}], "balance": [{"period_end": "2026-03-31", "assets": 0}]}) is None


def test_debt_status_three_levels_and_exclusions():
    from pipeline.metrics import debt_status
    b = lambda debt, cash: [{"period_end": "2025-03-31", "debt": 999.0, "cash": 1.0}, {"period_end": "2026-03-31", "debt": debt, "cash": cash}]
    assert debt_status(b(0.0, 10.0), "化学") == ("無借金", 0.0, 10.0)
    assert debt_status(b(100.0, 100.0), "化学")[0] == "実質無借金"              # 現金等 = 有利子負債 も、実質無借金
    assert debt_status(b(100.0, 99.0), "化学")[0] == "有借金"
    assert debt_status(b(100.0, None), "化学")[0] == "有借金"                   # 現金等が取れなければ、実質無借金とは言わない
    assert debt_status(b(0.0, 5.0), "銀行業") == (None, None, None)             # 金融業は、判定しない
    assert debt_status([{"period_end": "2026-03-31", "debt": None, "cash": 5.0}], "化学") == (None, None, None)   # 有利子負債が取れない
    old = [{"period_end": "2025-03-31", "debt": 0.0, "cash": 1.0}, {"period_end": "2026-03-31", "debt": None, "cash": 1.0}]
    assert debt_status(old, "化学")[0] == "無借金"                               # 直近が取れなければ、取れた直近の決算


def test_trends_rows_have_roa_debt_and_cash():
    from pipeline.trends import build_trends
    raw = {"financials": [{"period_end": "2026-03-31", "year": 2026, "revenue": 1000.0, "op_income": 100.0, "net_income": 60.0, "eps": 6.0}],
           "balance": [{"period_end": "2026-03-31", "equity": 600.0, "assets": 1200.0, "shares": 10.0, "debt": 300.0, "cash": 150.0}], "cashflow": []}
    row = build_trends(raw, [], {})[0]
    assert row["roa"] == 5.0 and row["roe"] == 10.0 and row["debt"] == 300.0 and row["cash"] == 150.0


def test_div_cal_groups_the_last_12_months_by_ex_month():
    from datetime import date
    from pipeline.metrics import div_cal
    divs = [("2025-03-28", 40.0), ("2025-09-29", 40.0), ("2026-03-30", 45.0), ("2026-06-01", 10.0), ("2026-06-20", 5.0), ("2024-12-01", 99.0)]
    # 2026-12-21 の1年前(2025-12-21)より後だけ。2025-03・2025-09 は含まれない。同じ月は、合計する
    assert div_cal(divs, date(2026, 12, 21)) == [[3, 45.0], [6, 15.0]]
    assert div_cal(divs, date(2026, 4, 1)) == [[3, 45.0], [9, 40.0]]   # 2025-03-28 は、1年より前
    assert div_cal([], date(2026, 12, 21)) == []


def test_yield_history_in_yen_uses_the_rate_of_the_payment_day_and_of_the_month_end():
    prices = [(f"2026-{m:02d}-28", 100.0) for m in range(1, 7)]
    divs_ = [("2026-01-20", 4.0)]
    rate = lambda ds: 100.0 if ds < "2026-03-01" else 200.0       # 3月から、円安(100円 → 200円)
    ys = dict(yield_history(prices, divs_, years=1, rate=rate))
    usd = dict(yield_history(prices, divs_, years=1))
    assert usd["2026-02-28"] == usd["2026-05-31"] == 4.0                       # ドル建ては、為替で動かない
    assert ys["2026-02-28"] == pytest.approx(4.0)                              # 為替が同じ(100円)なら、ドルと同じ
    assert ys["2026-04-30"] == pytest.approx(2.0)                              # 分配金は受け取った日の100円(400円)、株価は月末の200円(20,000円)→2%


def test_yield_history_weekly_takes_the_last_trading_day_of_each_week_over_the_same_years():
    from datetime import date, timedelta
    d0 = date(2024, 1, 1)                                                   # 月曜
    prices = [((d0 + timedelta(days=i)).isoformat(), 100.0) for i in range(0, 731) if (d0 + timedelta(days=i)).weekday() < 5]
    dv = [("2024-03-15", 2.0), ("2024-09-15", 2.0), ("2025-03-15", 2.0), ("2025-09-15", 2.0)]
    wk = yield_history(prices, dv, years=3, freq="week")
    assert all(date.fromisoformat(d).weekday() == 4 for d, _ in wk[:-1])    # 週の最後の営業日(金曜)。最後の1点だけは、最新の日
    assert wk[-1][0] == prices[-1][0]
    assert len({d for d, _ in wk}) == len(wk) and [d for d, _ in wk] == sorted(d for d, _ in wk)
    assert 90 <= len(wk) <= 100                                             # 最初の配当の日(2024-03-15)から約1年10か月ぶんの週(月末ごとなら、約22点)
    assert yield_history(prices, dv, years=3, freq="week")[-1][1] == pytest.approx(4.0)     # 直近12か月に払った4円 ÷ 株価100円
    assert dict(wk)["2024-03-22"] == pytest.approx(2.0)                      # 3月15日に払った2円が、窓に入った週から
    assert dict(wk)["2025-03-14"] == pytest.approx(4.0) and dict(wk)["2025-03-21"] == pytest.approx(4.0 - 2.0 + 2.0)


def test_yield_history_day_and_skip_warmup():
    from datetime import date, timedelta
    d0 = date(2024, 1, 1)
    prices = [((d0 + timedelta(days=i)).isoformat(), 100.0) for i in range(0, 731) if (d0 + timedelta(days=i)).weekday() < 5]
    dv = [("2024-03-15", 2.0), ("2024-09-15", 2.0), ("2025-03-15", 2.0), ("2025-09-15", 2.0)]
    day = yield_history(prices, dv, years=3, freq="day")
    assert [d for d, _ in day] == [p[0] for p in prices if p[0] >= "2024-03-15"]       # 営業日ごと(最初の配当の日から)
    assert dict(day)["2024-03-15"] == pytest.approx(2.0) and day[-1][1] == pytest.approx(4.0)
    # 最初の配当から12か月たつまでは、窓に配当が1回分しか入っていない(階段状の立ち上がり)ので、出さない
    sk = yield_history(prices, dv, years=3, freq="day", skip_warmup=True)
    assert sk[0][0] >= "2025-03-22" and all(d >= "2025-03-22" for d, _ in sk)       # 最初の配当(2024-03-15)から、12か月と1週間
    assert dict(sk)["2025-03-24"] == pytest.approx(4.0)
    # 月末ごとでも、同じ(skip_warmup)
    assert all(d >= "2025-03-22" for d, _ in yield_history(prices, dv, years=3, skip_warmup=True))
    # 日ごとの累積和は、週ごと・月末ごとと同じ値になる(同じ日の点で比べる)
    wk = dict(yield_history(prices, dv, years=3, freq="week"))
    assert all(dict(day)[d] == pytest.approx(v) for d, v in wk.items())
