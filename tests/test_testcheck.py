"""過去のデータでの検証(pipeline/testcheck.py)。先読みしないこと・減配の数え方"""
from datetime import date, timedelta

from pipeline import testcheck as tc

TODAY = date(2026, 12, 23)


def raw(dps, price=lambda d: 1000.0, splits=(), **fin):
    """3月決算。dps: {決算期: 年間配当}(9月と3月に半分ずつ)"""
    days, d = [], date(2010, 12, 23)
    while d <= TODAY:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    divs = sorted([(f"{y - 1}-09-28", v / 2) for y, v in dps.items()] + [(f"{y}-03-28", v / 2) for y, v in dps.items()])
    p = {"ni": 10e9, "eq": 50e9, "assets": 100e9, "shares": 1e8, "op_cf": 12e9, **fin}
    return {"code": "1", "name": "A", "fin": False, "prices": [(x, price(x)) for x in days], "divs": divs, "splits": list(splits),
            "turn": {x[:7]: 1e8 for x in days}, "periods": {f"{y}-03-31": dict(p) for y in (2022, 2023, 2024, 2025, 2026)}}


FLAT = {y: 40.0 for y in range(2012, 2027)}


def test_cut_is_counted_in_the_following_year_only():
    rows = {x["y"]: x for x in tc.cut_rows(raw({**FLAT, 2025: 30.0, 2026: 30.0}), TODAY)}
    assert (rows[2024]["cut1"], rows[2024]["big1"]) == (True, True)
    assert rows[2023]["cut1"] is False and rows[2023]["cut2"] is True
    assert rows[2025]["cut1"] is False and rows[2025]["cut2"] is None        # 2期先は、まだ分からない
    assert 2026 not in rows
    assert rows[2024]["ok"]["10年以上、減配していない"] is True                # 判定した時点では、減配していない
    assert rows[2025]["ok"]["10年以上、減配していない"] is False


def test_return_to_normal_after_special_dividend_is_not_a_cut():
    rows = {x["y"]: x for x in tc.cut_rows(raw({**FLAT, 2024: 80.0}), TODAY)}
    assert rows[2024]["cut1"] is False


def test_conditions_and_split_adjusted_shares():
    ok = tc.cut_rows(raw(FLAT), TODAY)[-1]["ok"]
    assert all(ok.values())
    assert tc.cut_rows(raw(FLAT, ni=5e9), TODAY)[-1]["ok"]["配当性向が70%以下"] is False      # EPS 50円に、配当40円
    split = tc.cut_rows(raw(FLAT, splits=[("2026-10-01", 2.0)]), TODAY)[-1]["ok"]                # 株数は2倍、EPS は半分の50円
    assert split["配当性向が70%以下"] is False
    assert tc.cut_rows(raw(FLAT, op_cf=None), TODAY)[-1]["ok"]["営業CFが、配当の1.5倍以上"] is None


def test_buy_line_uses_only_the_past_and_returns_include_dividends():
    drop = lambda d: 1000.0 if d < "2024-06-10" else 800.0   # noqa: E731
    a = {x["d"]: x for x in tc.price_rows(raw(FLAT, drop), TODAY)}
    b = {x["d"]: x for x in tc.price_rows(raw(FLAT, lambda d: 1000.0), TODAY)}
    assert a["2024-03"]["new"] == b["2024-03"]["new"]          # あとの値下がりは、前の判定に影響しない
    assert a["2024-06"]["new"] is True and round(a["2024-06"]["y"], 2) == 5.0
    assert round(b["2023-03"]["r1"], 1) == 4.0
    assert round(a["2024-03"]["r1"], 1) == -16.0
    assert "r1" not in a["2026-03"]


def test_report_shape():
    raws = [{**raw({**FLAT, 2025: 30.0} if i % 5 == 0 else FLAT, lambda d, i=i: 900.0 + (i * 37 + int(d[5:7]) * 13) % 200), "code": str(i)} for i in range(25)]
    r = tc.analyze(raws, TODAY)
    assert r["stocks"] == 25 and r["cut"]["groups"]["配当のある全銘柄"]["n"] == 100
    assert r["price"]["groups"]["全体(非減配10年以上)"]["y1"]["excess"] == 0


def test_broken_prices_are_not_used_for_buy_timing():
    """1日だけ桁の違う株価(データの誤り)を、もうけに数えない"""
    r = raw(FLAT, lambda d: 0.01 if d == "2023-03-31" else 1000.0)
    assert tc.broken_days(r["prices"], r["divs"]) == ["2023-03-31", "2023-04-03"]
    rows = {x["d"]: x for x in tc.price_rows(r, TODAY)}
    assert "2022-12" in rows and "r1" not in rows["2022-12"]        # 1年の間に、壊れた日がある
    assert "2023-03" not in rows and "2024-06" not in rows          # 目安の計算に、壊れた値が入る
    assert tc.broken_days([("2024-01-04", 1000.0), ("2024-01-05", 700.0)], [("2024-01-05", 20.0)]) == []
