from datetime import date

import pandas as pd

from pipeline import check, screen

CFG = {"min_yield": 3.0, "max_yield": 10.0,
       "quality": {"enabled": True, "min_yield": 1.5, "min_nocut_years": 10, "min_increase_years": 3}}


def test_judge_explains_each_condition():
    st = {"yield": 2.0, "increase_years": 1, "nocut_years": 9}
    (hy, hy_ok, _), (q, q_ok, why) = check.judge(st, CFG)
    assert (hy, hy_ok, q, q_ok) == ("高利回り枠", False, "優良枠", False)
    assert "非減配 9年" in why and "連続増配 1年" in why and "利回り" not in why
    st = {"yield": 2.0, "increase_years": 5, "nocut_years": 12}
    assert check.judge(st, CFG)[1][1] is True
    assert check.judge({"yield": 4.0, "increase_years": 0, "nocut_years": 0}, CFG)[0][1] is True


def test_report_runs_on_synthetic_frame(capsys):
    idx = pd.date_range("2016-01-04", "2026-12-01", freq="B")
    d = pd.DataFrame({"Close": 1000.0, "Dividends": 0.0}, index=idx)
    for y in range(2016, 2027):
        for m in (3, 9):
            d.loc[d.index[(d.index.year == y) & (d.index.month == m)][0], "Dividends"] = 10 + (y - 2016)
    check.report("9999", d, d, CFG, date(2026, 12, 9), {"name": "テスト", "sector": "x", "size": "大型"})
    out = capsys.readouterr().out
    assert "利回り" in out and "優良枠" in out and "全期間" in out
    assert screen.stats_from_frame(d, date(2026, 12, 9)) is not None


def test_report_handles_missing_data(capsys):
    check.report("0000", None, None, CFG, date(2026, 12, 9), {})
    assert "株価が取れませんでした" in capsys.readouterr().out
