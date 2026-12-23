"""一度きりの配当(特別配当・記念配当)を除いた、利回りと判定(dividends.recurring)"""
from datetime import date, timedelta

from pipeline.dividends import recurring
from pipeline.metrics import build
from pipeline.risk import forecast_cut

TODAY = date(2026, 12, 23)


def test_one_time_dividend_is_excluded():
    wni = {2023: 27.5, 2024: 30.0, 2025: 35.0, 2026: 85.0}
    assert recurring(wni, 87.5, 50.0, [[5, 62.5], [11, 25.0]], 5) == 50.0                                    # 40周年の記念配当40円
    assert recurring({2024: 4.0, 2025: 4.0, 2026: 10.0}, 10.0, 4.0, [[3, 10.0]], 3) == 4.0                    # 年1回
    assert recurring({2023: 18.25, 2024: 22.5, 2025: 27.5, 2026: 80.0}, 92.0, 46.0, [[3, 60.0], [9, 32.0]], 3) == 64.0      # 予想46円は低すぎる。1回分32円×2(会社の予想は65円)
    assert recurring({2024: 12.0, 2025: 13.0, 2026: 60.0}, 37.75, 15.0, [[3, 3.75], [6, 3.75], [9, 3.75], [12, 26.5]], 12) == 15.0


def test_ordinary_increase_or_doubtful_forecast_is_left_alone():
    assert recurring({2023: 26.0, 2024: 28.0, 2025: 35.0, 2026: 70.0}, 80.0, 39.0, [[3, 41.0], [9, 39.0]], 3) is None      # 安田倉庫。予想は、これからの株式分割の後の額
    assert recurring({2023: 40.0, 2024: 63.0, 2025: 90.0, 2026: 130.0}, 190.0, 140.0, [[3, 70.0], [9, 120.0]], 3) is None   # 中間だけで予想に届きそう。予想が古い
    assert recurring({2023: 60.0, 2024: 70.0, 2025: 75.0, 2026: 75.0}, 75.0, 75.0, [[3, 38.0], [9, 37.0]], 3) is None
    assert recurring({2023: 100.0, 2024: 150.0, 2025: 160.0, 2026: 144.0}, 144.0, 100.0, [[9, 144.0]], 9) is None            # 元の額より低い。減配の疑い
    assert recurring({2026: 85.0}, 87.5, None, [[5, 62.5], [11, 25.0]], 5) is None


def raw(fwd):   # 3月決算。期末20円+特別配当50円、中間20円
    days = [(TODAY - timedelta(days=i)).isoformat() for i in range(11 * 365, -1, -1)]
    divs = [(f"{y}-{m}-28", 20.0) for y in range(2016, 2027) for m in ("03", "09")]
    divs = [(d, 70.0 if d == "2026-03-28" else a) for d, a in divs]
    return {"code": "1", "name": "A", "prices": [(d, 1000.0) for d in days], "dividends": divs, "fundamentals": {"fwd_dps": fwd}, "financials": [{"period_end": f"{y}-03-31"} for y in (2025, 2026)]}


def test_yield_and_buy_line_exclude_one_time_dividend():
    m = build(raw(40.0), TODAY)["metrics"]
    assert (m["yield"], m["yield_ttm"], m["reg_dividend"], m["ttm_dividend"]) == (4.0, 9.0, 40.0, 90.0)
    assert m["buy_price"] <= 1000.0
    assert forecast_cut(m) is None and not any("予想" in w for w in m["risk_warnings"])            # 元の額に戻るだけ。減配とは言わない
    n = build(raw(90.0), TODAY)["metrics"]
    assert (n["yield"], n["reg_dividend"]) == (9.0, None)
