import io
from datetime import date

import pandas as pd

from pipeline import screen

TODAY = date(2026, 12, 9)
UNI = [(c, c * 2, "業種", "中型") for c in ("1111", "2222", "3333", "4444", "5555", "6666", "7777")]
CFG = {
    "min_yield": 3.5, "max_yield": 12, "max_stocks": 3,   # 合計
    "quality": {"enabled": True, "min_yield": 3.0, "min_nocut_years": 10, "min_increase_years": 3},
}


def st(y, inc=0, nocut=0):
    return {"price": 1000, "ttm": y * 10, "yield": y, "increase_years": inc, "nocut_years": nocut}


STATS = {
    "1111": st(4.0), "2222": st(9.0), "3333": st(20.0),              # 3333: 特別配当らしい高利回りは除外
    "4444": st(3.2, inc=12, nocut=12),                               # 利回りは低めだが増配を続けた優良株
    "5555": st(3.2, inc=1, nocut=12),                                # 非減配は長いが増配が少ない
    "6666": st(2.0, inc=15, nocut=15),                               # 優良でも利回りが、優良の下限(3%)に届かない
}


def codes(rows):
    return [r["code"] for r in rows]


def test_pick_targets_high_yield_or_quality_and_excludes_the_rest():
    rows = screen.pick(STATS, UNI, {**CFG, "max_stocks": 10})
    # 3333(利回り20%)は除外。5555は増配が足りず、6666は利回りが下限(3%)未満なので、優良にならない
    assert sorted(codes(rows)) == ["1111", "2222", "4444"]
    assert {r["code"]: r["reason"] for r in rows} == {"1111": "高利回り", "2222": "高利回り", "4444": "優良"}


def test_pick_keeps_everything_under_the_limit_and_does_not_use_scores():
    stats = {"1111": {**st(4.0), "score": 10}, "2222": {**st(9.0), "score": 99}, "3333": st(5.0)}
    cfg = {**CFG, "max_stocks": 10, "quality": {**CFG["quality"], "enabled": False}}
    assert sorted(codes(screen.pick(stats, UNI, cfg))) == ["1111", "2222", "3333"]   # 上限以内なら、全部入る(スコアで外さない)


def test_pick_order_when_over_the_limit_quality_then_sweet_spot_then_low_yield_first():
    stats = {"1111": st(6.0, nocut=6), "2222": st(10.0, nocut=6), "3333": st(4.0, nocut=6),   # 3333: 利回り3〜5%
             "4444": st(3.2, inc=12, nocut=12), "5555": st(8.0, nocut=9), "6666": st(4.5, nocut=7)}
    cfg = {**CFG, "max_stocks": 4}
    # 優良(4444) → 利回り3〜5%(3333, 6666。利回りの低い順) → 残り(利回りの低い順: 1111)
    assert codes(screen.pick(stats, UNI, cfg)) == ["4444", "3333", "6666", "1111"]
    assert codes(screen.pick(stats, UNI, {**cfg, "max_stocks": 2})) == ["4444", "3333"]
    assert codes(screen.pick(stats, UNI, {**cfg, "max_stocks": 6}))[-2:] == ["5555", "2222"]


def test_quality_candidates_need_nocut_and_ignore_increase_when_zero():
    cfg = {**CFG, "max_stocks": 10, "quality": {**CFG["quality"], "min_increase_years": 0}}
    stats = {"4444": st(3.2, inc=2, nocut=10), "5555": st(3.2, inc=1, nocut=12), "6666": st(3.2, inc=0, nocut=12),
             "1111": st(3.2, inc=9, nocut=9)}   # 1111は非減配が足りない
    assert sorted(codes(screen.pick(stats, UNI, cfg))) == ["4444", "5555", "6666"]    # 増配を問わない


def test_quality_min_yield_is_applied():
    cfg = {**CFG, "max_stocks": 10, "quality": {**CFG["quality"], "min_increase_years": 0, "min_yield": 3.0}}
    stats = {"4444": st(2.9, nocut=12), "5555": st(3.0, nocut=12)}
    assert codes(screen.pick(stats, UNI, cfg)) == ["5555"]   # 3%未満の優良は、入れない(検証で、その後が弱かった)


def test_high_yield_needs_min_nocut_years():
    stats = {"1111": st(8.0, nocut=2), "2222": st(5.0, nocut=5), "3333": st(4.0, nocut=9)}   # 1111は、減配が多くて利回りだけ高い
    cfg = {**CFG, "min_nocut_years": 5, "max_stocks": 5, "quality": {**CFG["quality"], "enabled": False}}
    assert sorted(codes(screen.pick(stats, UNI, cfg))) == ["2222", "3333"]
    assert sorted(codes(screen.pick(stats, UNI, {**cfg, "min_nocut_years": 0}))) == ["1111", "2222", "3333"]


def test_quality_can_be_disabled():
    cfg = {**CFG, "max_stocks": 10, "quality": {**CFG["quality"], "enabled": False}}
    rows = screen.pick(STATS, UNI, cfg)
    assert all(r["reason"] == "高利回り" for r in rows) and "4444" not in codes(rows)


def test_stock_in_both_is_not_duplicated_and_counts_as_quality():
    stats = {"1111": st(4.0, inc=12, nocut=12)}
    rows = screen.pick(stats, UNI, CFG)
    assert codes(rows) == ["1111"] and rows[0]["reason"] == "優良"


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
    cfg = {**CFG, "quality": {**CFG["quality"], "min_increase_years": 0, "min_turnover_man": 10000}}
    a, b, c = st(3.2, nocut=12), st(3.2, nocut=12), st(3.2, nocut=12)
    a["turnover"], b["turnover"] = 1.5e8, 6000e4   # bは、売買代金が足りない。cは、取れていないので除かない
    quality = [r for r in screen.pick({"4444": a, "5555": b, "6666": c}, UNI, cfg) if r["reason"] == "優良"]
    assert codes(quality) == ["4444", "6666"]


def test_stats_from_frame_adds_turnover():
    d = _frame(1000.0, {2026: 10.0})
    d["Volume"] = 20000.0
    assert screen.stats_from_frame(d, TODAY)["turnover"] == 1000.0 * 20000.0


def test_stats_from_frame_does_not_compute_a_score_but_proxy_score_still_works():
    """自動選定は、簡易スコアを使わない(検証で、その後のリターンと逆の関係だったため)。検証用(backtest)の関数は、残す。"""
    d = _frame(1000.0, {y: 10.0 + (y - 2016) for y in range(2016, 2027)})
    d["Volume"] = 20000.0
    st_ = screen.stats_from_frame(d, TODAY)
    assert "score" not in st_
    close = d["Close"].dropna()
    divs = [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in d["Dividends"][d["Dividends"] > 0].items()]
    sc = screen.proxy_score(close, divs, d, TODAY, st_["increase_years"], st_["nocut_years"])
    assert isinstance(sc, int) and 0 <= sc <= 100


def test_market_of_reads_the_jpx_segment():
    assert screen.market_of("プライム（内国株式）") == "プライム"
    assert screen.market_of("スタンダード（内国株式）") == "スタンダード"
    assert screen.market_of("グロース（内国株式）") == "グロース"
    assert screen.market_of("ETF・ETN") is None
    assert screen.market_of("プライム（外国株式）") is None      # 外国株は、対象外
    assert screen.market_of(None) is None


def test_load_markets_covers_all_domestic_markets_not_only_the_screened_ones(monkeypatch):
    df = pd.DataFrame({
        "コード": [1301, 7203, 4444, 1306],
        "銘柄名": ["A", "B", "C", "ETF"],
        "市場・商品区分": ["プライム（内国株式）", "スタンダード（内国株式）", "グロース（内国株式）", "ETF・ETN"],
    })
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    monkeypatch.setattr(screen, "download_list", lambda: buf.getvalue())
    assert screen.load_markets() == {"1301": "プライム", "7203": "スタンダード", "4444": "グロース"}


def test_quality_has_no_yield_cap_when_max_yield_is_null_so_a_crash_does_not_drop_it():
    stats = {"1111": st(15.0, nocut=12), "2222": st(15.0, nocut=3), "3333": st(25.0, nocut=12), "4444": st(8.0, nocut=7)}
    base = {**CFG, "max_stocks": 10, "min_nocut_years": 5, "quality": {**CFG["quality"], "min_increase_years": 0}}
    # 上限を書かない(これまでどおり): 優良も、高利回りと同じ上限(12%)。ショックで利回りが跳ね上がると、外れる
    assert codes(screen.pick(stats, UNI, base)) == ["4444"]
    # null: 優良の候補は、上限なし。非減配10年以上の1111・3333は残り、非減配が短い2222(高利回り)は、上限10%のまま外れる
    cfg = {**base, "quality": {**base["quality"], "max_yield": None}}
    picked = screen.pick(stats, UNI, cfg)
    assert sorted(codes(picked)) == ["1111", "3333", "4444"]
    assert {r["code"]: r["reason"] for r in picked} == {"1111": "優良", "3333": "優良", "4444": "高利回り"}
    # 数を書くと、その値が上限
    assert sorted(codes(screen.pick(stats, UNI, {**base, "quality": {**base["quality"], "max_yield": 20}}))) == ["1111", "4444"]


def test_stats_from_frame_fixes_a_dividend_on_the_split_day():
    """分割と同じ日の配当を、Yahooが分割後の額に直さないとき(宝&CO)、候補の段階でも、直してから利回りを出す"""
    today = date(2026, 12, 22)
    idx = pd.bdate_range(end=today, periods=300)
    df = pd.DataFrame({"Close": 1418.0, "Dividends": 0.0, "Stock Splits": 0.0}, index=idx)
    d1, d2 = idx[idx >= "2026-05-28"][0], idx[idx >= "2026-11-27"][0]
    df.loc[d1, "Dividends"] = 20.0
    df.loc[d2, "Dividends"] = 90.0           # 分割前の額のまま
    df.loc[d2, "Stock Splits"] = 3.0
    s = screen.stats_from_frame(df, today)
    assert s["ttm"] == 50.0 and round(s["yield"], 2) == round(50 / 1418 * 100, 2)
    del df["Stock Splits"]                    # 分割の列がなければ、そのまま(古い形)
    assert screen.stats_from_frame(df, today)["ttm"] == 110.0
