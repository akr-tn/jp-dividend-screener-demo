import json
from datetime import date

from pipeline import dividends as dv

TODAY = date(2026, 12, 17)

# 花王(4452)のYahooの配当記録(全部。株式分割は調整済み)。2012年に決算期を3月から12月に変えた
_KAO = ("2000-03-28:5.0 2000-09-26:6.0 2001-03-27:6.0 2001-09-25:6.5 2002-03-26:6.5 2002-09-25:7.5 2003-03-26:7.5 2003-09-25:8.0 "
        "2004-03-26:8.0 2004-09-27:9.5 2005-03-28:9.5 2005-09-27:12.5 2006-03-28:12.5 2006-09-26:13.0 2007-03-27:13.0 2007-09-25:13.5 "
        "2008-03-26:13.5 2008-09-25:14.0 2009-03-26:14.0 2009-09-25:14.0 2010-03-29:14.5 2010-09-28:14.5 2011-03-29:14.5 2011-09-28:14.5 "
        "2012-03-28:15.5 2012-09-26:15.5 2012-12-26:15.5 2013-06-26:16.0 2013-12-26:16.0 2014-06-26:17.0 2014-12-26:18.0 2015-06-26:19.0 "
        "2015-12-28:21.0 2016-06-28:23.0 2016-12-28:24.0 2017-06-28:27.0 2017-12-27:28.0 2018-06-27:30.0 2018-12-26:30.0 2019-06-26:32.5 "
        "2019-12-27:32.5 2020-06-29:35.0 2020-12-30:35.0 2021-06-29:36.0 2021-12-29:36.0 2022-06-29:37.0 2022-12-29:37.0 2023-06-29:37.5 "
        "2023-12-28:37.5 2024-06-27:38.0 2024-12-27:38.0 2025-06-27:38.5 2025-12-29:38.5 2026-06-29:39.0")
KAO = [(a.split(":")[0], float(a.split(":")[1])) for a in _KAO.split()]
KAO_CHANGE = {"old_fy_month": 3, "last_old_fy_end": "2012-03-31", "first_new_fy_end": "2012-12-31"}


def test_periods_group_by_fiscal_year_and_skip_unfinished():
    # 3月決算: 中間(9月)と期末(3月)で1期。2024年3月期 = 2023-09 と 2024-03
    d = [("2023-09-26", 10.0), ("2024-03-27", 10.0), ("2024-09-26", 11.0), ("2025-03-27", 11.0), ("2025-09-25", 12.0)]
    total, count = dv.periods(d, date(2026, 1, 10), 3)
    assert total == {2024: 20.0, 2025: 22.0} and count == {2024: 2, 2025: 2}    # 2026年3月期(2025-09〜)は、終わっていない


def test_periods_with_fiscal_year_change():
    total, count = dv.periods(KAO, TODAY, 12, KAO_CHANGE)
    assert total[2011] == 30.0 and count[2011] == 2        # 2012年3月期 = 2011年度(2011-09-28 と 2012-03-28)
    assert total[2012] == 31.0 and count[2012] == 2        # 2012年4〜12月の9か月の期(2012-09-26 と 2012-12-26)
    assert total[2013] == 32.0 and 2026 not in total       # 変更後は暦年。2026年は終わっていない


def test_find_skips_special_dividend_and_extra_payments():
    annual = {2020: 20, 2021: 21, 2022: 40, 2023: 22, 2024: 23}
    assert dv.find_skips(annual, {y: 2 for y in annual}) == {2022: dv.KIND_SPECIAL}         # 回数は同じで、金額だけ大きい
    assert dv.find_skips(annual, {2020: 2, 2021: 2, 2022: 3, 2023: 2, 2024: 2}) == {2022: dv.KIND_COUNT}   # 回数が多い
    assert dv.find_skips({2020: 20, 2021: 21, 2022: 40, 2023: 41}, {y: 2 for y in range(2020, 2024)}) == {}   # 戻らない(本当の増配)
    assert dv.find_skips({2020: 20, 2021: 40, 2023: 22}, {2020: 2, 2021: 2, 2023: 2}) == {}   # 年が飛んでいる所は判断しない


def test_streaks_skip_bridges_the_skipped_year():
    annual = {2020: 20, 2021: 21, 2022: 40, 2023: 22, 2024: 23}
    assert dv.streaks(annual) == (1, 1)                                    # 飛ばさないと、2023が「減配」に見えて途切れる
    assert dv.streaks(annual, {2022}) == (3, 3)                            # 2022を飛ばして、2020→2021→2023→2024と、直接くらべる


def test_skips_that_do_not_change_the_streak_are_not_reported():
    d = [(f"{y}-06-25", a) for y, a in ((2010, 10.0), (2011, 20.0), (2012, 10.0), (2013, 9.0), (2014, 9.5), (2015, 10.0), (2016, 11.0))]
    r = dv.analyze(d, date(2026, 12, 17), 12)
    assert r["check"]["skipped"] == []              # 2011年の山は、2013年の減配より前。連続増配の年数には関係しない
    assert (r["inc"], r["nocut"]) == (3, 3)


def test_drop_partial_oldest():
    annual, counts = {2015: 5, 2016: 12, 2017: 13, 2018: 14}, {2015: 1, 2016: 2, 2017: 2, 2018: 2}
    assert dv.drop_partial_oldest(annual, counts, False) == ({2016: 12, 2017: 13, 2018: 14}, 2015)   # 回数が少ない=途中まで
    full = {2015: 2, 2016: 2, 2017: 2, 2018: 2}
    assert dv.drop_partial_oldest(annual, full, False) == (annual, None)                              # 回数が同じなら残す
    assert dv.drop_partial_oldest(annual, full, True)[1] == 2015                                       # 切られた履歴は、回数に関係なく除く


def test_kao_without_override_is_bridged_but_not_exact():
    r = dv.analyze(KAO, TODAY, 12)
    assert [s["year"] for s in r["check"]["skipped"]] == [2012]            # 2012年(3回払い)を見つけて、飛ばす
    assert r["check"]["skipped"][0]["kind"] == dv.KIND_COUNT
    assert (r["inc"], r["nocut"]) == (13, 24)                              # 飛ばさなければ (12, 12)。暦年の合計の2010・2011が同額で、連続増配は13止まり


def test_kao_with_fiscal_year_change_override():
    r = dv.analyze(KAO, TODAY, 12, False, {"fy_change": KAO_CHANGE, "note": "決算期を変更"})
    assert r["check"]["skipped"] == [] and r["check"]["note"] == "決算期を変更"
    assert (r["inc"], r["nocut"]) == (25, 25)                              # 取得できる履歴(2000年〜)の範囲で、毎期、増配
    assert r["check"]["dropped"] == 1999                                   # 最初の期(1999年度)は、2000-03-28の期末配当だけ=途中まで
    assert r["check"]["from"] == 2000 and r["check"]["to"] == 2025 and r["check"]["periods"] == 26


def test_overrides_file_is_valid():
    data = dv.load_overrides()
    assert "4452" in data
    for code, o in data.items():
        assert code.isdigit() or code[:-1].isdigit(), code
        ch = o.get("fy_change")
        if ch:
            assert 1 <= int(ch["old_fy_month"]) <= 12
            assert date.fromisoformat(ch["last_old_fy_end"]) < date.fromisoformat(ch["first_new_fy_end"])
    json.dumps(data, ensure_ascii=False)


def test_load_overrides_missing_file_is_empty(tmp_path):
    assert dv.load_overrides(tmp_path / "none.json") == {}


# ---- 株式分割と同じ日の配当(Yahooが、分割後の額に直さないことがある) ----
def test_split_day_dividend_is_divided_when_yahoo_left_it_in_pre_split_terms():
    """宝&CO(7921)の実例: 2026-11-27に3分割。同じ日の中間配当90円(分割前の額)が、そのまま入っている。ほかの履歴は、分割後の額(20円)"""
    divs = [("2025-11-27", 20.0), ("2026-05-28", 20.0), ("2026-11-27", 90.0)]
    fixed, fixes = dv.fix_split_day(divs, [("2026-11-27", 3.0)])
    assert fixed == [("2025-11-27", 20.0), ("2026-05-28", 20.0), ("2026-11-27", 30.0)]
    assert fixes == [["2026-11-27", 90.0, 30.0, 3.0]]
    f5, _ = dv.fix_split_day([("2026-03-30", 16.5), ("2026-09-29", 100.0)], [("2026-09-29", 5.0)])     # 阿波銀行: 5分割
    assert f5[-1] == ("2026-09-29", 20.0)


def test_split_day_dividend_is_kept_when_already_on_post_split_terms_or_not_comparable():
    same, fixes = dv.fix_split_day([("2026-05-28", 20.0), ("2026-11-27", 30.0)], [("2026-11-27", 3.0)])   # Yahooが直したあと: 二重に割らない
    assert same[-1][1] == 30.0 and fixes == []
    assert dv.fix_split_day([("2026-11-27", 90.0)], [("2026-11-27", 3.0)])[1] == []                       # 比べる配当がなければ、直さない
    assert dv.fix_split_day([("2024-12-27", 26.25), ("2025-06-27", 10.0)], [("2025-06-27", 4.0)])[1] == []   # 減配後の額(10円)が近い: 直さない
    assert dv.fix_split_day([("2026-05-28", 20.0), ("2026-06-01", 90.0)], [("2026-11-27", 3.0)])[1] == []   # 分割と別の日の配当は、触らない
    assert dv.fix_split_day([("2026-05-28", 20.0), ("2026-11-27", 90.0)], [])[1] == []                    # 分割なし


def test_split_day_fix_handles_reverse_split_and_keeps_the_input_intact():
    divs = [("2026-05-28", 20.0), ("2026-11-27", 3.0)]
    fixed, fixes = dv.fix_split_day(divs, [("2026-11-27", 0.1)])      # 10株を1株に併合: 分割前の額(3円)は、30円
    assert fixed[-1] == ("2026-11-27", 30.0) and fixes[0][3] == 0.1
    assert divs[-1] == ("2026-11-27", 3.0)                           # 入力は変えない


def test_split_day_fix_makes_ttm_and_yield_sane():
    """直したあとの、直近12か月の配当と利回り(株価1418円): 20+30=50円で3.5%。直す前は、110円で7.8%だった"""
    from pipeline.metrics import ttm_at
    divs = [("2025-11-27", 20.0), ("2026-05-28", 20.0), ("2026-11-27", 90.0)]
    today = date(2026, 12, 22)
    assert round(ttm_at(divs, today) / 1418 * 100, 1) == 7.8
    fixed, _ = dv.fix_split_day(divs, [("2026-11-27", 3.0)])
    assert ttm_at(fixed, today) == 50.0 and round(ttm_at(fixed, today) / 1418 * 100, 1) == 3.5


def test_split_day_fix_uses_the_dividend_after_too_and_skips_ambiguous_cases():
    """前後の配当に、はっきり近いときだけ直す。どちらの解釈でも同じくらいのとき(配当が、分割の前後で、実際に大きく変わった可能性)は、直さない"""
    # 日本製鉄(5401)型: 分割後の配当が12円・12円と続く。分割の日の60円(分割前の額)だけが浮いている → 直す(直前の配当がなくても、直後で決まる)
    f, fx = dv.fix_split_day([("2025-09-29", 60.0), ("2026-03-30", 12.0), ("2026-09-29", 12.0)], [("2025-09-29", 5.0)])
    assert f[0] == ("2025-09-29", 12.0) and fx
    # 直前9円・直後12円で、分割の日が14.5円(2分割): 直しても(7.25円)直さなくても、前後との距離が同じくらい → 直さない
    assert dv.fix_split_day([("2025-09-27", 9.0), ("2026-02-26", 14.5), ("2026-08-28", 12.0)], [("2026-02-26", 2.0)])[1] == []
    # 直前21.75円・直後27.5円で、分割の日が44.5円(4分割): 同じくらい → 直さない
    assert dv.fix_split_day([("2025-09-29", 21.75), ("2026-03-30", 44.5), ("2026-09-29", 27.5)], [("2026-03-30", 4.0)])[1] == []
    # 直前76.5円・直後216円で、分割の日が195円(2分割): 同じくらい → 直さない
    assert dv.fix_split_day([("2025-03-28", 76.5), ("2025-09-29", 195.0), ("2026-03-30", 216.0)], [("2025-09-29", 2.0)])[1] == []


def test_fiscal_estimate_confirmed_plus_same_period_last_year():
    """今期の見込み = 今期の確定分 + 前年同時期の残り。3月決算・年2回(9月・3月)、今日=2026-12-22 → 今期は2027年3月期"""
    from datetime import date
    divs = [("2025-03-28", 30.0), ("2025-09-29", 20.0), ("2026-03-30", 35.0), ("2026-09-29", 25.0)]
    e = dv.fiscal_estimate(divs, date(2026, 12, 22), 3)
    assert (e["fy"], e["fy_end"]) == (2027, "2027-03-31")
    assert (e["confirmed"], e["remaining"], e["est"]) == (25.0, 35.0, 60.0)     # 9月の25円 + 去年3月の35円(去年の期末の分)
    assert (e["n_confirmed"], e["n_remaining"]) == (1, 1)


def test_fiscal_estimate_december_fiscal_year_and_edges():
    from datetime import date
    # 12月決算・年2回(6月・12月)。今日=2026-06-30 → 確定=今年6月の55円、残り=去年12月の50円
    divs = [("2025-06-27", 50.0), ("2025-12-29", 50.0), ("2026-06-29", 55.0)]
    e = dv.fiscal_estimate(divs, date(2026, 6, 30), 12)
    assert (e["fy"], e["confirmed"], e["remaining"], e["est"]) == (2026, 55.0, 50.0, 105.0)
    # 決算期の初日(まだ何も出ていない)は、前の期と同じ額になる(去年の同じ時期の分すべて)
    e = dv.fiscal_estimate(divs, date(2026, 1, 5), 12)
    assert (e["fy"], e["confirmed"], e["remaining"], e["est"]) == (2026, 0.0, 100.0, 100.0)   # 去年の6月(50)+12月(50)
    # 配当が1つもなければ None。去年の同時期も、今期の確定も0なら None
    assert dv.fiscal_estimate([], date(2026, 6, 30), 12) is None
    assert dv.fiscal_estimate([("2020-06-29", 10.0)], date(2026, 6, 30), 12) is None


def test_fiscal_estimate_year_end_day_and_leap_day():
    """期末の日は、今期に入る。うるう日(2月29日)の前年同日は、2月28日"""
    from datetime import date
    divs = [("2025-12-29", 40.0), ("2026-06-29", 45.0)]
    e = dv.fiscal_estimate(divs, date(2026, 12, 31), 12)
    assert e["fy"] == 2026 and e["confirmed"] == 45.0       # 12月31日は、2026年12月期の最後の日(終わっていない)
    assert dv._years_ago(date(2028, 2, 29)) == date(2027, 2, 28)


def test_fiscal_view_uses_company_forecast_when_available_and_floors_at_confirmed():
    from datetime import date
    from pipeline.metrics import _fiscal_view
    divs = [("2025-03-28", 30.0), ("2025-09-29", 20.0), ("2026-03-30", 35.0), ("2026-09-29", 25.0)]
    annual = {2025: 50.0, 2026: 60.0}
    fcst = {"2027": {"annual": 100.0, "interim": 25.0, "year_end": 75.0, "t": "2026-11-13", "id": "1", "doc": "2027年3月期 第2四半期決算短信"}}
    m = {}
    est = _fiscal_view(m, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, fcst)
    assert est["source"] == "company" and est["est"] == 100.0 and est["forecast"]["year_end"] == 75.0
    assert (m["est_dividend"], m["est_yield"], m["est_src"]) == (100.0, 10.0, "company")
    assert (m["fy_year"], m["fy_dividend"]) == (2026, 60.0)       # 前期の実績は、会社予想と関係なく、確定した値
    # 会社予想が、確定した分より少ないときは、確定した分を下限にする
    m = {}
    est = _fiscal_view(m, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, {"2027": {"annual": 10.0, "t": "2026-05-01", "id": "2"}})
    assert est["est"] == 25.0 and est["source"] == "company"
    # 会社予想が、ほかの決算期のものなら使わず、推定のまま
    m = {}
    est = _fiscal_view(m, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, {"2026": {"annual": 999.0, "t": "2026-05-01", "id": "3"}})
    assert est["source"] == "estimate" and est["est"] == 60.0 and m["est_src"] == "estimate"
    assert _fiscal_view({}, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, None)["source"] == "estimate"


def test_fiscal_view_rejects_a_forecast_far_above_past_dividends_as_a_split_mismatch():
    from datetime import date
    from pipeline.metrics import _fiscal_view
    divs = [("2025-03-28", 30.0), ("2025-09-29", 20.0), ("2026-03-30", 35.0), ("2026-09-29", 25.0)]
    annual = {2025: 50.0, 2026: 60.0}
    # 前期60円・直近12か月60円の、2.5倍(150円)以上は、分割などによる基準のずれとして、使わない
    m = {"ttm_dividend": 60.0}
    est = _fiscal_view(m, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, {"2027": {"annual": 150.0, "t": "2026-11-13", "id": "1"}})
    assert est["source"] == "estimate" and est["est"] == 60.0 and est["forecast_rejected"] == {"annual": 150.0, "t": "2026-11-13"}
    assert m["est_src"] == "estimate" and m["est_dividend"] == 60.0
    # 2.5倍に届かない増配は、会社予想として使う
    m = {"ttm_dividend": 60.0}
    est = _fiscal_view(m, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, {"2027": {"annual": 149.0, "t": "2026-11-13", "id": "1"}})
    assert est["source"] == "company" and est["est"] == 149.0 and "forecast_rejected" not in est
    # 減配の予想は、使う(分割ではなく、実際の減配の可能性)
    m = {"ttm_dividend": 60.0}
    assert _fiscal_view(m, annual, {"skipped": []}, divs, date(2026, 12, 22), 3, 1000.0, {"2027": {"annual": 20.0, "t": "2026-11-13", "id": "1"}})["est"] == 25.0   # 確定した分(25円)が、下限
