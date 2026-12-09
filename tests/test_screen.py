from datetime import date, timedelta

import pandas as pd

from pipeline import screen

CFG = {"min_yield": 3.5, "max_yield": 12, "max_stocks": 2}
UNI = [("1111", "A", "銀行"), ("2222", "B", "商社"), ("3333", "C", None), ("4444", "D", None)]


def test_pick_filters_sorts_and_limits():
    ys = {"1111": (1000, 40, 4.0), "2222": (1000, 90, 9.0), "3333": (1000, 200, 20.0), "4444": (1000, 80, 8.0)}
    picked = screen.pick(ys, UNI, CFG)
    assert [p["code"] for p in picked] == ["2222", "4444"]  # 20%(特配)は除外、上位2件
    assert picked[0]["name"] == "B" and picked[0]["sector"] == "商社"


def test_pick_skips_watchlist_codes():
    ys = {"1111": (1000, 40, 4.0), "2222": (1000, 90, 9.0)}
    assert [p["code"] for p in screen.pick(ys, UNI, CFG, {"2222"})] == ["1111"]


def test_yield_from_frame():
    today = date(2026, 12, 9)
    idx = pd.bdate_range(end=today, periods=300)
    df = pd.DataFrame({"Close": 1000.0, "Dividends": 0.0}, index=idx)
    df.iloc[-40, df.columns.get_loc("Dividends")] = 40.0
    price, ttm, y = screen.yield_from_frame(df, today - timedelta(days=365))
    assert (price, ttm, round(y, 2)) == (1000.0, 40.0, 4.0)


def test_yield_from_frame_without_dividend_is_none():
    idx = pd.bdate_range(end=date(2026, 12, 9), periods=30)
    df = pd.DataFrame({"Close": 1000.0, "Dividends": 0.0}, index=idx)
    assert screen.yield_from_frame(df, date(2025, 12, 9)) is None


def test_find_links():
    html = '<a href="/a/data_j.xlsx">x</a><a href="/b/other.pdf">y</a>'
    assert screen.find_links(html) == ["https://www.jpx.co.jp/a/data_j.xlsx"]
