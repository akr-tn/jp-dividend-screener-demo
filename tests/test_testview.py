"""「テスト」タブの判定(pipeline/testview.py)"""
import json

from pipeline import config, sample, testview as tv

GOOD = {"price": 900.0, "price_date": "2026-12-23", "nocut_years": 12, "est_src": "company", "est_dividend": 40.0, "fy_base": 38.0, "fy_dividend": 38.0,
        "ttm_dividend": 39.0, "payout": 40.0, "earnings_stable": True, "latest_loss": False, "cash_div_cover": 3.0, "equity_ratio": 50.0, "is_financial": False,
        "quarter_yoy": {"stale": False, "items": {"net_income": {"pct": 5.0, "kind": "pct"}}}, "market_cap": 1e11, "avg_turnover": 1e8, "per_vs_self": 0.9, "pbr_vs_self": 1.1}
MONTHS = [[f"{2021 + i // 12}-{i % 12 + 1:02d}-28", 4.0] for i in range(60)]
PRICES = [[d, 900.0] for d, _ in MONTHS]

ANNUAL = [{"year": y, "dividend": 20.0 + 3 * i} for i, y in enumerate(range(2020, 2027))]


def run(over=None, level="低", **detail):
    s = {"code": "1111", "metrics": {**GOOD, **(over or {})}, "cut_risk": {"level": level}}
    return tv.judge(s, {"yield_history": MONTHS, "price_history": PRICES, "annual_dividends": ANNUAL, **detail})


def test_states():
    r = run()
    assert r["st"] == "buy" and r["t"]["px"] == 1000 and all(r["ok"])
    assert run({"price": 1040.0})["st"] == "near"
    assert run({"price": 1200.0})["st"] == "wait"
    assert run({"per_vs_self": 1.3})["st"] == "wait"                         # 目安には届いたが、PERもPBRも過去より高い
    assert run({"per_vs_self": None, "pbr_vs_self": None})["st"] == "wait"   # 割安かを確かめられない


def test_falling_or_slow_growing_stocks_are_not_a_buy():
    fell = [[d, 1300.0 if d < "2025-06" else 900.0] for d, _ in MONTHS]
    r = run(price_history=fell)
    assert r["st"] == "wait" and r["hold"] == ["急落中(3年の高値から31%安い)"]
    year = [[d, 1230.0] for d, _ in MONTHS]
    assert run(price_history=year)["hold"] == ["急落中(1年前から27%安い)"]
    slow = [{"year": y, "dividend": 38.0 if y > 2022 else 36.0} for y in range(2020, 2027)]
    r = run(annual_dividends=slow)
    assert r["st"] == "wait" and r["hold"][0].startswith("増配が遅い")
    assert run(annual_dividends=slow[2:])["hold"] == ["5年の増配を確かめられない"]
    assert run({"price": 1040.0}, annual_dividends=slow)["st"] == "wait"        # あと少し、にも出さない


def test_long_term_conditions_are_never_offset_by_cheapness():
    cheap = {"price": 300.0}
    for over in ({"nocut_years": 9}, {"est_dividend": 37.0}, {"payout": 71.0}, {"payout": -5.0}, {"latest_loss": True}, {"cash_div_cover": 1.4},
                 {"equity_ratio": 29.0}, {"market_cap": 4e10}, {"avg_turnover": 1e7},
                 {"quarter_yoy": {"stale": False, "items": {"net_income": {"pct": -28.6, "kind": "pct"}}}}):
        assert run({**cheap, **over})["st"] == "ng", over
    assert run(cheap, level="中")["st"] == "ng"
    for key in ("payout", "equity_ratio", "market_cap", "cash_div_cover", "earnings_stable"):      # 取れない指標は、合格にしない
        r = run({**cheap, key: None})
        assert r["st"] == "ng" and None in r["ok"], key


def test_financials_skip_cash_and_equity():
    assert run({"is_financial": True, "cash_div_cover": -2.0, "equity_ratio": 6.0})["st"] == "buy"


def test_dividend_base():
    flat = {2024: 38.0, 2025: 38.0, 2026: 39.0}
    low = {**GOOD, "est_src": "estimate", "est_dividend": 42.0, "ttm_dividend": 40.0, "fwd_dps": 39.0, "fwd_warn": False}
    assert tv.dividend_base(GOOD, flat) == (40.0, "company")
    assert tv.dividend_base(low, flat) == (39.0, "low")
    assert tv.dividend_base({**low, "fy_base": 30.0, "fy_dividend": 60.0}, flat)[0] == 30.0      # 前期が特別配当
    assert tv.dividend_base({**low, "fwd_warn": True, "fwd_dps": 20.0}, flat)[0] is None         # 増えていないのに、予想だけ半分。どちらが正しいか分からない
    wni = {**low, "ttm_dividend": 87.5, "est_dividend": 87.5, "fwd_dps": 50.0, "fwd_warn": True, "reg_dividend": 50.0}
    assert tv.dividend_base(wni, {2024: 30.0, 2025: 35.0, 2026: 85.0}) == (50.0, "special")      # 記念配当40円を除いた額
    assert tv.dividend_base({**wni, "reg_dividend": None, "fwd_dps": None, "fwd_warn": False}, {2024: 30.0, 2025: 35.0, 2026: 85.0})[0] is None
    assert tv.dividend_base({**GOOD, "est_dividend": 19.0}, flat)[0] is None                     # ちょうど半分は、分割かもしれない


def test_target_line():
    t, _ = tv.target(GOOD, [[d, 1.5] for d, _ in MONTHS], PRICES, {})
    assert t["y"] == 3.0 and t["floor"]
    spike = MONTHS[:48] + [[d, 8.0] for d, _ in MONTHS[48:]]      # 特別配当で、利回りが高かった12か月
    t, _ = tv.target(GOOD, spike, PRICES, {})
    assert t["y"] == 4.0 and t["months"] == 48
    assert tv.target(GOOD, MONTHS[:30], PRICES, {})[0] is None


def test_since_is_carried_while_state_is_same():
    s = {"code": "1111", "metrics": dict(GOOD), "cut_risk": {"level": "低"}}
    det = {"1111": {"yield_history": MONTHS, "price_history": PRICES, "annual_dividends": ANNUAL}}
    first = tv.build([s], det)
    s["metrics"]["price_date"] = "2026-12-24"
    assert tv.build([s], det, first)["stocks"]["1111"]["since"] == "2026-12-23"
    s["metrics"]["price"] = 2000.0
    assert tv.build([s], det, first)["stocks"]["1111"]["since"] == "2026-12-24"


def test_written_with_dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    sample.main()
    d = json.loads((tmp_path / "test_view.json").read_text())
    assert set(d["stocks"]) == {s["code"] for s in json.loads((tmp_path / "stocks.json").read_text())["stocks"]}
    assert len(d["conditions"]) == 9
