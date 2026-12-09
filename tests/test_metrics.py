from datetime import date

from pipeline.metrics import annual_dividends, build, streaks, ttm_at, yield_history

TODAY = date(2026, 6, 15)


def divs(*pairs):
    return [(f"{y}-{m:02d}-20", a) for y, m, a in pairs]


def test_annual_dividends_excludes_current_year():
    d = divs((2024, 3, 10), (2024, 9, 10), (2025, 3, 12), (2026, 3, 15))
    assert annual_dividends(d, TODAY) == {2024: 20, 2025: 12}


def test_streaks_increase_and_nocut():
    assert streaks({2021: 10, 2022: 12, 2023: 12, 2024: 14, 2025: 16}) == (2, 4)


def test_streaks_stop_at_cut():
    # 2025=2024(増配ではない)→増配0年 / 2023の減配で非減配は2年(2024, 2025)
    assert streaks({2022: 10, 2023: 8, 2024: 9, 2025: 9}) == (0, 2)


def test_streaks_gap_year_breaks_streak():
    assert streaks({2020: 10, 2023: 20, 2024: 22}) == (1, 1)


def test_ttm_window():
    d = [("2025-06-14", 5.0), ("2025-06-16", 7.0), ("2026-03-15", 11.0)]  # 1つ目は365日より前
    assert ttm_at(d, TODAY) == 18  # 2025-06-16 と 2026-03-15 のみ


def test_yield_history_monthly():
    prices = [(f"2026-{m:02d}-{day:02d}", 1000.0) for m in range(1, 7) for day in (10, 28)]
    ys = yield_history(prices, [("2026-01-20", 40.0)], years=0)
    assert ys and all(abs(v - 4.0) < 1e-9 for _, v in ys)


def test_build_end_to_end():
    prices = [(f"{y}-{m:02d}-{day:02d}", 1000.0) for y in range(2021, 2027)
              for m in range(1, 13) for day in (5, 25) if (y, m) <= (2026, 6)]
    dv = divs(*[(y, mth, 10 + y - 2020) for y in range(2020, 2027) for mth in (3, 9) if (y, mth) <= (2026, 6)])
    raw = {"code": "0000", "name": "t", "prices": prices, "dividends": dv,
           "fundamentals": {"per": 10, "pbr": 1.0, "payout": 40}, "financials": []}
    s = build(raw, today=TODAY)
    assert s["metrics"]["increase_years"] >= 4
    assert s["metrics"]["yield"] is not None and s["metrics"]["yield"] > 0
    assert 0 <= s["signal"]["score"] <= 100
    assert s["signal"]["label"] in ("買い時", "検討", "様子見")
