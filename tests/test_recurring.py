"""一度きりの配当(特別配当・記念配当)を除いた、利回りと判定(dividends.recurring)"""
from datetime import date, timedelta

from pipeline.dividends import recurring
from pipeline.metrics import build
from pipeline.risk import forecast_cut

TODAY = date(2026, 12, 23)


def test_recurring():
    wni = {2023: 27.5, 2024: 30.0, 2025: 35.0, 2026: 85.0}
    assert recurring(wni, 87.5, 50.0) == (50.0, True)                                             # 40周年の記念配当40円
    assert recurring({2023: 18.25, 2024: 22.5, 2025: 27.5, 2026: 80.0}, 92.0, 46.0) == (46.0, True)
    assert recurring({2023: 60.0, 2024: 70.0, 2025: 75.0, 2026: 75.0}, 75.0, 75.0) == (None, False)
    assert recurring({2023: 188.0, 2024: 194.0, 2025: 194.0, 2026: 234.0}, 266.0, 136.0) == (None, False)      # 予想が、増える前より低い。予想のずれの疑い
    assert recurring({2025: 40.0, 2026: 40.0}, 40.0, 20.0) == (None, False)                       # 増えていないので、特別配当ではない
    assert recurring(wni, 87.5, None) == (None, False)
    assert recurring({2023: 60.0, 2024: 100.0, 2025: 110.0, 2026: 120.0}, 120.0, 80.0) == (80.0, False)        # 続く額は80円。元の水準より低いので、減配の警告は残す


def raw(fwd):
    days = [(TODAY - timedelta(days=i)).isoformat() for i in range(11 * 365, -1, -1)]
    divs = [(f"{y}-{m}-28", 20.0) for y in range(2016, 2027) for m in ("03", "09")]
    divs = [(d, 70.0 if d == "2026-03-28" else a) for d, a in divs]
    return {"code": "1", "name": "A", "prices": [(d, 1000.0) for d in days], "dividends": divs, "fundamentals": {"fwd_dps": fwd}}


def test_yield_and_buy_line_exclude_one_time_dividend():
    m = build(raw(40.0), TODAY)["metrics"]
    assert (m["yield"], m["yield_ttm"], m["reg_dividend"], m["ttm_dividend"]) == (4.0, 9.0, 40.0, 90.0)
    assert m["buy_price"] <= 1000.0
    assert forecast_cut(m) is None and not any("予想" in w for w in m["risk_warnings"])            # 元の額に戻るだけ。減配とは言わない
    n = build(raw(90.0), TODAY)["metrics"]
    assert (n["yield"], n["reg_dividend"]) == (9.0, None)
