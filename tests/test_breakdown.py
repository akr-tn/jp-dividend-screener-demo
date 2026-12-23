"""決算短信の、普通配当・特別配当の内訳(pipeline/breakdown.py)。文例は、実際の決算短信(2026年)のもの"""
import json
from datetime import date

import pytest

from pipeline import breakdown as b
from pipeline.dividends import regular
from pipeline.metrics import build
from pipeline.risk import forecast_cut
from pipeline import testview as tv

HEAD = "2027年3月期 第2四半期(中間期)決算短信〔日本基準〕(連結)\n2.配当の状況\n年間配当金\n第1四半期末 第2四半期末 第3四半期末 期末 合計\n円 銭 円 銭 円 銭 円 銭 円 銭\n"
ARGO = HEAD + """2026年3月期 - 80.00 - 60.00 -
2027年3月期 - 32.00
2027年3月期(予想) - 33.00 65.00
(注)1 直近に公表されている配当予想からの修正の有無 : 無
2 当社は、2025年10月1日を効力発生日として普通株式1株につき4株の割合で株式分割を行っております。
3 2026年3月期期末配当額は、特別配当40円00銭を含んでおります。
4 2027年3月期中間配当額は、特別配当10円00銭を含んでおります。
5 2027年3月期期末配当額(予想)は、特別配当10円00銭を含んでおります。"""


@pytest.mark.parametrize("text, want", [
    ("(注)2025年12月期第2四半期末配当金の内訳 普通配当50円00銭 記念配当75円00銭(創業100周年記念配当)\n2025年12月期期末配当金の内訳 普通配当72円00銭 記念配当75円00銭", {"2025": {"q2": 75.0, "q4": 75.0}}),
    ("2.2026年3月期の期末配当金及び2027年3月期の第2四半期末配当金には、創立80周年記念配当40円をそれぞれ\n含んでいます。", {"2026": {"q4": 40.0}, "2027": {"q2": 40.0}}),
    ("(注)2026年3月期の年間配当金は、普通配当100円に記念配当100円を加えた200円を予定しております。\nなお、2027年3月期については、普通配当100円を50円増配し、年間配当金150円", {"2026": {"y": 100.0}}),
    ("2027年3月期における第2四半期末配当金及び期末配当金には、それぞれ成長指標達成に伴う特別\n配当が50円含まれております。", {"2027": {"q2": 50.0, "q4": 50.0}}),
    ("(注2)2026年3月期配当金の内訳 第1四半期末:記念配当 85円、第2四半期末:普通配当 70円\n第3四半期末:記念配当 90円、期末 :普通配当 75円", {"2026": {"q1": 85.0, "q3": 90.0}}),
    ("2.2026年9月期末配当金の内訳(普通配当144円00銭、記念配当50円00銭)", {"2026": {"q4": 50.0}}),
    ("2026年3月期末配当金の内訳 普通配当 4.00 特別配当 6.00", {"2026": {"q4": 6.0}}),
    ("(注) 8年3月期期末配当金の内訳 普通配当 30円00銭 特別配当 30円00銭", {"2026": {"q4": 30.0}}),
    ("2026年3月期期末配当金の内訳 普通配当40円 特別配当5円 記念配当3円", {"2026": {"q4": 8.0}}),
    ("3 2027年3月期年間配当額(予想)は、特別配当20円00銭(中間配当10円00銭、期末配当10円00銭)を含んでおります。", {"2027": {"y": 20.0}}),
    ("なお、株式分割前基準の2026年5月期の期末配当金は普通配当45円、記念配当80円、年間配当金は170円となります。", {}),
    ("配当予想の修正は「業績予想および配当予想の修正(増配、記念配当)に関するお知らせ」をご覧ください。", {}),
])
def test_notes(text, want):
    assert b.notes(HEAD + text) == want


def test_table_and_record():
    r = b.from_pdf_text(ARGO, "2027年3月期第2四半期(中間期)決算短信〔日本基準〕(連結)", "2026-11-06 15:45:00", "1")
    assert (r["fy"], r["annual"], r["prev"], r["split"], r["full"]) == (2027, 65.0, None, True, False)
    assert r["extra"] == {"2026": {"q4": 40.0}, "2027": {"q2": 10.0, "q4": 10.0}}
    full = "2025年3月期 ― 10.00 ― 12.00 22.00 1,010 29.1 2.0\n2026年3月期 ― 17.00 ― 32.00 49.00 2,180 37.9 4.0\n2027年3月期\n(予想) ― 29.00 ― 20.00 49.00 45.4"
    assert b.table(full) == {"fy": 2027, "annual": 49.0, "prev": 49.0}
    assert b.table("2026年3月期 - 0.00 - 13.00 13.00\n2027年3月期 - 0.00\n2027年3月期(予想) - - -") == {"fy": 2027, "annual": None, "prev": 13.0}
    assert b.table("2 0 2 6年1 2月 期(予想) 3.75 3.75 3.75 3.75 15.00  35.5")["annual"] == 15.0
    assert b.table("2027年3月期中間期 57.00 12.00") is None


def rec(**k):
    return {"fy": 2027, "annual": 65.0, "prev": 60.0, "extra": {}, "split": False, "full": True, "t": "2026-11-06", "id": "2", "doc": "短信", "url": None, **k}


def test_regular_uses_the_tanshin_first():
    y, cal = {2024: 22.5, 2025: 27.5, 2026: 80.0}, [[3, 60.0], [9, 32.0]]
    go = lambda ttm=92.0, r=None, fy=2027, fwd=46.0: regular(y, ttm, fwd, cal, 3, r, fy)   # noqa: E731
    assert go(r=rec(extra={"2026": {"q4": 40.0}, "2027": {"q2": 10.0, "q4": 10.0}}, split=True)) == (45.0, "special")
    assert go() == (64.0, "guess") and go(r=rec(fy=2026)) == (64.0, "guess")               # 短信がない・決算期が違うときは、推定
    assert go(ttm=50.0, r=rec(annual=None, prev=50.0, extra={"2026": {"q4": 10.0}})) == (40.0, "special")      # 予想が未定なら、前期の普通配当
    assert go(ttm=113.0, r=rec(annual=76.0, prev=75.0)) == (76.0, "count")                 # 年1回から年2回に変わっただけ
    assert go(ttm=100.0, r=rec(annual=70.0, prev=100.0)) == (70.0, "lower")
    assert go(ttm=100.0, r=rec(annual=70.0, prev=100.0, full=False)) == (64.0, "guess")       # 前期の短信を読んでいない。記載がないとは言えないので、推定に頼る
    assert go(ttm=80.0, r=rec(annual=None, prev=70.0, split=True)) == (None, None)         # 安田倉庫。株式分割の途中で、年間の予想がない
    assert go(ttm=60.0, r=rec(annual=90.0, extra={"2027": {"q4": 10.0}})) == (None, None)  # 普通配当だけで、直近12か月より多い


def test_build_compares_ordinary_dividends():
    days = [f"{y}-{m:02d}-{d:02d}" for y in range(2016, 2027) for m in range(1, 13) for d in (1, 8, 15, 22)]
    raw = {"code": "1", "name": "A", "prices": [(d, 1000.0) for d in days if d <= "2026-12-22"], "fundamentals": {},
           "dividends": [(f"{y}-{m}-28", 50.0 if (y, m) == (2026, "03") else 20.0) for y in range(2016, 2027) for m in ("03", "09")],
           "financials": [{"period_end": f"{y}-03-31"} for y in (2025, 2026)]}
    r = rec(annual=44.0, prev=70.0, extra={"2026": {"q4": 30.0}, "2027": {"q4": 4.0}})
    m = build({**raw, "div_breakdown": r}, date(2026, 12, 23))["metrics"]
    assert (m["reg_dividend"], m["reg_src"], m["yield"], m["yield_ttm"], m["est_src"], m["fwd_extra"], m["fy_base"]) == (40.0, "special", 4.0, 7.0, "company", 4.0, 40.0)
    assert forecast_cut(m) is None and tv.dividend_base(m, {}) == (40.0, "special")
    m = build({**raw, "div_breakdown": rec(annual=44.0, prev=70.0)}, date(2026, 12, 23))["metrics"]
    assert m["reg_src"] == "lower" and forecast_cut(m)["base"] == 70.0      # 特別配当の記載がないのに予想が低い。減配の予想として知らせる


def test_ordinary_base_after_a_split_and_total_forecast():
    from pipeline.metrics import _ordinary_base
    m = {"est_src": "company", "est_dividend": 65.0, "fy_dividend": 80.0, "fy_base": 80.0}
    _ordinary_base(m, rec(prev=None, split=True, extra={"2026": {"q4": 40.0}, "2027": {"y": 20.0}}), {"fy": 2027})
    assert (m["fy_base"], m["fwd_extra"]) == (40.0, 20.0) and forecast_cut(m) is None           # アルゴグラフィックス
    m = {"est_src": "company", "est_dividend": 115.0, "fy_dividend": 115.0, "fy_base": 115.0}
    _ordinary_base(m, rec(annual=115.0, prev=115.0, extra={"2027": {"q2": 30.0}}), {"fy": 2027})
    assert forecast_cut(m) is None and m["fwd_extra"] == 30.0                                   # 記念配当を入れて、前期と同じ額。減配とは言わない


def test_tanshin_on_another_share_basis_is_not_used():
    from pipeline.metrics import _tanshin
    old = rec(annual=245.0, prev=218.0, t="2026-05-20")
    assert _tanshin(old, {}, {2026: 14.53}, 16.0) == (None, {})                                 # 短信のあとに株式分割(東京海上HD)
    assert _tanshin(rec(annual=None, prev=70.0, split=True), {"2027": {"annual": 58.5, "t": "2026-11-05"}}, {2026: 70.0}, 80.0)[1] == {}     # 分割前39円+分割後19.5円
    assert _tanshin(rec(annual=150.0, prev=145.0, t="2026-05-15"), {"2027": {"annual": 200.0, "t": "2026-11-13"}}, {2026: 145.0}, 160.0)[0]["annual"] == 200.0
    assert _tanshin(rec(), {}, {2026: 60.0}, 62.0)[1]["2027"]["annual"] == 65.0
    assert regular({2024: 150.0, 2025: 160.0, 2026: 144.0}, 144.0, 100.0, [[9, 144.0]], 9, rec(annual=100.0, prev=194.0, extra={"2026": {"q4": 50.0}}), 2027) == (100.0, "lower")


def test_merge_keeps_breakdown_from_the_full_year_report():
    old, new = rec(t="2026-05-15", extra={"2025": {"q4": 1.0}, "2026": {"q4": 40.0}}), rec(t="2026-11-06", prev=None, full=False, annual=70.0)
    m = b.merge(old, new)
    assert (m["annual"], m["prev"], m["extra"], m["full"]) == (70.0, 60.0, {"2026": {"q4": 40.0}}, True)
    assert b.merge(new, old) == m


def test_old_forecast_is_dropped_when_the_newest_report_is_unreadable():
    doc = lambda i, title, t: {"id": i, "title": title, "pubdate": t, "document_url": f"https://x/{i}.pdf"}   # noqa: E731
    full = "2025年3月期 - 0.00 - 30.00 30.00 1 2 3\n2026年3月期 - 0.00 - 50.00 50.00 1 2 3\n2027年3月期(予想) - 0.00 - 45.00 45.00 1\n(注)2026年3月期期末配当金の内訳 普通配当40円 特別配当10円"
    docs = [doc("a", "2027年3月期 第2四半期(中間期)決算短信", "2026-11-10 15:00:00"), doc("b", "2026年3月期 決算短信", "2026-05-10 15:00:00")]
    go = lambda ds: b.read_docs("1111", ds, date(2026, 12, 23), get=lambda u: u.encode(), pdf_text=lambda x: full if b"/b.pdf" in x else "", pause=0)   # noqa: E731
    r = go(docs)
    assert (r["annual"], r["prev"], r["extra"], r["full"]) == (None, 50.0, {"2026": {"q4": 10.0}}, True)
    assert go(docs[1:])["annual"] == 45.0 and go(docs[1:])["url"] == "https://www2.jpx.co.jp/disc/11110/b.pdf"
    assert go([]) is None


def test_from_summary_reads_the_note_in_xbrl():
    nf = lambda c, v: f'<ix:nonFraction name="tse-ed-t:DividendPerShare" contextRef="{c}" scale="0">{v}</ix:nonFraction>'   # noqa: E731
    htm = ("<html><style>期末</style><p>配当の状況</p>" + nf("PriorYearDuration_AnnualMember_NonConsolidatedMember_ResultMember", "60.00")
           + nf("CurrentYearDuration_AnnualMember_NonConsolidatedMember_ForecastMember", "65.00") + "<p>(注)2026年3月期期末配当額は、特別<span>配当</span>40円00銭を&#160;含んでおります。</p></html>")
    r = b.from_summary(htm, "2027年3月期 第2四半期(中間期)決算短信", "2026-11-06", "9", {"2027": {"annual": 65.0}})
    assert (r["fy"], r["annual"], r["prev"], r["extra"]) == (2027, 65.0, 60.0, {"2026": {"q4": 40.0}})


def test_update_backfills_a_few_and_remembers_failures(tmp_path):
    p = tmp_path / "b.json"
    calls = []
    read = lambda c, today: calls.append(c) or (rec() if c != "2" else None)   # noqa: E731
    s = b.update(p, {"9": rec(full=False)}, ["1", "2", "3", "9"], date(2026, 12, 23), limit=2, read=read)
    assert calls == ["1", "2"] and s["codes"] == 2
    b.update(p, {}, ["1", "2", "3", "9"], date(2026, 12, 24), read=read)
    assert calls == ["1", "2", "3", "9"]            # 読めなかった銘柄は、しばらく試さない。前期の内訳がない銘柄(9)は、補う
    assert json.loads(p.read_text())["items"]["9"]["full"] is True
