import io
from datetime import date

import pandas as pd

from pipeline import screen

TODAY = date(2026, 12, 9)
UNI = [(c, c * 2, "業種", "中型") for c in ("1111", "2222", "3333", "4444", "5555", "6666")]
CFG = {
    "min_yield": 3.5, "max_yield": 12, "max_stocks": 3,   # 合計(優良 + 高利回り)
    "quality": {"enabled": True, "min_yield": 1.5, "min_nocut_years": 10, "min_increase_years": 3, "max_stocks": 5},
}


def st(y, inc=0, nocut=0):
    return {"price": 1000, "ttm": y * 10, "yield": y, "increase_years": inc, "nocut_years": nocut}


STATS = {
    "1111": st(4.0), "2222": st(9.0), "3333": st(20.0),              # 3333: 特別配当らしい高利回りは除外
    "4444": st(2.0, inc=12, nocut=12),                               # 利回りは低いが増配を続けた優良株
    "5555": st(2.0, inc=1, nocut=12),                                # 非減配は長いが増配が少ない
    "6666": st(1.0, inc=15, nocut=15),                               # 優良でも利回りが低すぎる
}


def codes(rows):
    return [r["code"] for r in rows]


def test_high_yield_slot_filters_sorts_and_limits():
    rows = [r for r in screen.pick(STATS, UNI, CFG) if r["reason"] == "高利回り"]
    assert codes(rows) == ["2222", "1111"]  # 20%は除外。利回りの高い順


def test_total_limit_includes_quality_and_quality_comes_first():
    rows = screen.pick(STATS, UNI, {**CFG, "max_stocks": 2})
    assert [(r["code"], r["reason"]) for r in rows] == [("4444", "優良"), ("2222", "高利回り")]   # 優良を先に、残りを利回り順で埋める
    assert codes(screen.pick(STATS, UNI, {**CFG, "max_stocks": 1})) == ["4444"]
    cfg = {**CFG, "max_stocks": 10, "quality": {**CFG["quality"], "max_stocks": 0}}
    assert codes(screen.pick(STATS, UNI, cfg)) == ["2222", "1111"]   # 優良の上限が0なら、優良は選ばない


def test_quality_slot_picks_low_yield_but_long_streak():
    rows = screen.pick(STATS, UNI, CFG)
    quality = [r for r in rows if r["reason"] == "優良"]
    assert codes(quality) == ["4444"]  # 5555は増配が少ない、6666は利回り1.0%で下限未満


def test_high_yield_slot_requires_min_nocut_years():
    stats = {"1111": st(8.0, nocut=2), "2222": st(5.0, nocut=5), "3333": st(4.0, nocut=9)}   # 1111は、減配が多くて利回りだけ高い
    cfg = {**CFG, "min_nocut_years": 5, "max_stocks": 5, "quality": {**CFG["quality"], "enabled": False}}
    assert codes(screen.pick(stats, UNI, cfg)) == ["2222", "3333"]
    assert codes(screen.pick(stats, UNI, {**cfg, "min_nocut_years": 0})) == ["1111", "2222", "3333"]


def test_quality_slot_without_increase_requirement_sorts_by_nocut_then_increase():
    cfg = {**CFG, "quality": {**CFG["quality"], "min_increase_years": 0}}
    stats = {"4444": st(2.0, inc=2, nocut=10), "5555": st(2.0, inc=1, nocut=12), "6666": st(2.0, inc=0, nocut=12),
             "1111": st(2.0, inc=9, nocut=9)}   # 1111は非減配が足りない
    quality = [r for r in screen.pick(stats, UNI, cfg) if r["reason"] == "優良"]
    assert codes(quality) == ["5555", "6666", "4444"]   # 増配を問わない。非減配の長い順→同じなら増配の長い順


def test_quality_slot_can_be_disabled():
    cfg = {**CFG, "quality": {**CFG["quality"], "enabled": False}}
    assert all(r["reason"] == "高利回り" for r in screen.pick(STATS, UNI, cfg))


def test_stock_in_both_slots_is_not_duplicated():
    stats = {"1111": st(4.0, inc=12, nocut=12)}
    rows = screen.pick(stats, UNI, CFG)
    assert codes(rows) == ["1111"] and rows[0]["reason"] == "優良"   # 両方に当てはまるなら、優良として扱う


def test_pick_skips_watchlist_codes_and_adds_meta():
    rows = screen.pick(STATS, UNI, CFG, {"2222", "4444"})
    assert codes(rows) == ["1111"]   # ウォッチ銘柄は、枠の数に入れない(外した分を、次の候補が埋める)
    assert rows[0]["name"] == "11111111" and rows[0]["sector"] == "業種" and rows[0]["size"] == "中型"


def _frame(price, dividends_by_year, today=TODAY):
    """営業日の価格と、年ごとの配当(年1回・12月に支払い)を持つ DataFrame。"""
    idx = pd.bdate_range(end=today, periods=2800)
    df = pd.DataFrame({"Close": price, "Dividends": 0.0}, index=idx)
    for year, amt in dividends_by_year.items():
        day = idx[(idx.year == year) & (idx.month == 6)]
        if len(day):
            df.loc[day[0], "Dividends"] = amt
    return df


def test_stats_from_frame_yield_and_streaks():
    divs = {y: 10 + (y - 2015) * 2 for y in range(2015, 2027)}  # 毎年増配、2026は当年(未確定)
    s = screen.stats_from_frame(_frame(1000.0, divs), TODAY)
    assert round(s["yield"], 2) == 3.2   # 直近12ヶ月の配当(2026年6月)32円 ÷ 1000円
    assert s["increase_years"] >= 9 and s["nocut_years"] >= 9


def test_stats_from_frame_detects_cut():
    divs = {2020: 20, 2021: 22, 2022: 10, 2023: 12, 2024: 14, 2025: 16}
    s = screen.stats_from_frame(_frame(1000.0, {**divs, 2026: 18}), TODAY)
    # 2022の減配で途切れる。決算月がわからないので12通りで数え、その最大(2026年6月の配当を、決算が終わった期に入れる月の数え方)
    assert s["increase_years"] == 4 and s["nocut_years"] == 4
    assert s["increase_years"] < 5                                # 減配をまたいでは数えない


def test_stats_from_frame_without_dividend_is_none():
    df = pd.DataFrame({"Close": 1000.0, "Dividends": 0.0}, index=pd.bdate_range(end=TODAY, periods=30))
    assert screen.stats_from_frame(df, TODAY) is None


def test_find_links():
    html = '<a href="/a/data_j.xlsx">x</a><a href="/b/other.pdf">y</a>'
    assert screen.find_links(html) == ["https://www.jpx.co.jp/a/data_j.xlsx"]


def test_load_universe_reads_size_and_universe_meta(monkeypatch):
    df = pd.DataFrame({
        "コード": [1301, 7203, 9999], "銘柄名": ["A", "B", "C"], "市場・商品区分": ["プライム（内国株式）"] * 3,
        "33業種区分": ["水産・農林業", "輸送用機器", "-"],
        "規模区分": ["TOPIX Small 1", "TOPIX Core30", "-"],
    })
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    monkeypatch.setattr(screen, "download_list", lambda: buf.getvalue())
    uni = screen.load_universe(["プライム"])
    assert uni == [("1301", "A", "水産・農林業", "小型"), ("7203", "B", "輸送用機器", "大型"), ("9999", "C", None, None)]
    assert screen.universe_meta(uni)["7203"] == {"name": "B", "sector": "輸送用機器", "size": "大型"}


def test_quality_slot_skips_illiquid_stocks():
    cfg = {**CFG, "quality": {**CFG["quality"], "min_increase_years": 0, "min_turnover_man": 5000}}
    a, b, c = st(2.0, nocut=12), st(2.0, nocut=12), st(2.0, nocut=12)
    a["turnover"], b["turnover"] = 6000e4, 3000e4   # bは、売買代金が足りない。cは、取れていないので除かない
    quality = [r for r in screen.pick({"4444": a, "5555": b, "6666": c}, UNI, cfg) if r["reason"] == "優良"]
    assert codes(quality) == ["4444", "6666"]


def test_stats_from_frame_adds_turnover():
    d = _frame(1000.0, {2026: 10.0})
    d["Volume"] = 20000.0
    assert screen.stats_from_frame(d, TODAY)["turnover"] == 1000.0 * 20000.0
