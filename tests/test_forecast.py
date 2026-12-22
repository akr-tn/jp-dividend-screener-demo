"""決算短信(XBRL)からの、配当予想の取り込み。ixbrl の形は、実際の決算短信(2026-11)で確認したもの"""
import io
import json
import zipfile
from datetime import date

from pipeline import forecast as fc


def nf(ctx, val, scale="0", name="tse-ed-t:DividendPerShare"):
    return f'<ix:nonFraction name="{name}" contextRef="{ctx}" unitRef="JPY" decimals="2" scale="{scale}">{val}</ix:nonFraction>'


def ixbrl(*pairs, extra=""):
    return "<html><body>" + "".join(nf(c, v) for c, v in pairs) + extra + "</body></html>"


# 三菱UFJ型: 2027年3月期の中間決算(中間は実績48円・期末予想52円・年間予想100円)
Q2 = [
    ("PriorYearDuration_AnnualMember_NonConsolidatedMember_ResultMember", "86.00"),
    ("CurrentYearDuration_SecondQuarterMember_NonConsolidatedMember_ResultMember", "48.00"),
    ("CurrentYearDuration_YearEndMember_NonConsolidatedMember_ForecastMember", "52.00"),
    ("CurrentYearDuration_AnnualMember_NonConsolidatedMember_ForecastMember", "100.00"),
]


def test_title_fiscal_year_and_tanshin_filter():
    assert fc.fy_of_title("2027年３月期 第２四半期（中間期）決算短信〔日本基準〕(連結)") == (2027, 3)
    assert fc.fy_of_title("（訂正・数値データ訂正）「2027年３月期　第２四半期（中間期）決算短信〔日本基準〕（連結）」の一部") == (2027, 3)
    assert fc.fy_of_title("配当予想の修正に関するお知らせ") is None
    assert fc.is_tanshin("2026年12月期第３四半期決算短信〔日本基準〕(連結)")
    assert not fc.is_tanshin("2026年10月期 決算短信（REIT）") and not fc.is_tanshin("2027年3月期 決算短信補足説明資料")


def test_parse_interim_tanshin_gives_this_years_annual_forecast():
    out = fc.parse(ixbrl(*Q2), "2027年3月期 第2四半期（中間期）決算短信〔日本基準〕(連結)", "2026-11-13 16:15:00", "1296132")
    assert list(out) == ["2027"]
    e = out["2027"]
    assert (e["annual"], e["year_end"], e["interim"], e["t"], e["id"]) == (100.0, 52.0, 48.0, "2026-11-13", "1296132")


def test_parse_full_year_tanshin_gives_next_years_forecast_and_this_years_result():
    htm = ixbrl(
        ("CurrentYearDuration_YearEndMember_NonConsolidatedMember_ResultMember", "2.00"),
        ("CurrentYearDuration_AnnualMember_NonConsolidatedMember_ResultMember", "2.00"),
        ("NextYearDuration_SecondQuarterMember_NonConsolidatedMember_ForecastMember", "0.00"),
        ("NextYearDuration_YearEndMember_NonConsolidatedMember_ForecastMember", "5.00"),
        ("NextYearDuration_AnnualMember_NonConsolidatedMember_ForecastMember", "5.00"))
    out = fc.parse(htm, "2026年10月期決算短信〔日本基準〕(連結)", "2026-12-09 15:00:00", "9")
    assert out["2026"]["annual"] == 2.0 and out["2027"]["annual"] == 5.0 and out["2027"]["year_end"] == 5.0


def test_annual_is_interim_plus_year_end_when_no_annual_forecast():
    htm = ixbrl(("CurrentYearDuration_SecondQuarterMember_NonConsolidatedMember_ResultMember", "20.00"),
                ("CurrentYearDuration_YearEndMember_NonConsolidatedMember_ForecastMember", "25.00"))
    assert fc.parse(htm, "2027年3月期 第2四半期決算短信", "2026-11-13", "1")["2027"]["annual"] == 45.0


def test_ignores_blank_dash_and_self_closed_cells_and_other_elements():
    """空・「－」・自己閉じ(値なし)のセルは、読まない。自己閉じのタグが、次の値を巻き込まない(実際の決算短信で起きた不具合)"""
    nil = '<ix:nonFraction name="tse-ed-t:DividendPerShare" contextRef="CurrentYearDuration_AnnualMember_NonConsolidatedMember_UpperMember" xsi:nil="true" scale="0"/>'
    htm = ("<html>" + nil + "（注）当社は…" + nf("CurrentYearDuration_AnnualMember_NonConsolidatedMember_ForecastMember", "30.00")
           + nf("CurrentYearDuration_YearEndMember_NonConsolidatedMember_ForecastMember", "－", scale="")
           + nf("CurrentYearDuration_AnnualMember_NonConsolidatedMember_ResultMember", "9.00", name="tse-ed-t:NetSales") + "</html>")
    f = fc.facts(htm)
    assert f == {("Current", "Annual", "Forecast"): 30.0}


def test_nothing_without_a_forecast_or_fiscal_year():
    assert fc.parse("<html></html>", "2027年3月期 第2四半期決算短信", "2026-11-13", "1") == {}
    assert fc.parse(ixbrl(*Q2), "決算短信", "2026-11-13", "1") == {}


def test_merge_entry_prefers_newer_announcement():
    old = {"annual": 90.0, "t": "2026-08-01", "id": "5"}
    new = {"annual": 100.0, "t": "2026-11-13", "id": "9"}
    assert fc.merge_entry(old, new)["annual"] == 100.0 and fc.merge_entry(new, old)["annual"] == 100.0
    assert fc.merge_entry(None, new) is new


def zip_of(htm):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("XBRLData/Summary/tse-scedjpsm-83060-20261113383060-ixbrl.htm", htm)
        z.writestr("XBRLData/Attachment/other.htm", "<html></html>")
    return b.getvalue()


def test_update_reads_new_disclosures_once_and_skips_old_or_unknown(tmp_path):
    path = tmp_path / "dividend_forecast.json"
    item = {"id": "1296132", "company_code": "83060", "title": "2027年3月期 第2四半期（中間期）決算短信〔日本基準〕(連結)",
            "pubdate": "2026-11-13 16:15:00", "url_xbrl": "u1"}
    other = {**item, "id": "2", "company_code": "99990", "url_xbrl": "u2"}      # アプリにない銘柄は、読まない
    gone = {**item, "id": "3", "company_code": "83060", "url_xbrl": "u3"}       # 期限切れ(取れない)は、数えて、先へ進む
    zips = {"u1": zip_of(ixbrl(*Q2))}
    calls = []

    def get_zip(u):
        calls.append(u)
        return zips.get(u)

    r = fc.update(path, {"8306"}, date(2026, 11, 13), get_list=lambda d: [item, other, gone] if d == date(2026, 11, 13) else [],
                  get_zip=get_zip, pause=0)
    assert r["written"] and r["read"] == 1 and r["download_failed"] == 1 and "u2" not in calls
    d = json.loads(path.read_text())
    assert d["items"]["8306"]["2027"]["annual"] == 100.0 and "1296132" in d["seen"]
    # 2回目: 読み終えた開示は、読み直さない(取れなかったものは、また試す)
    calls.clear()
    fc.update(path, {"8306"}, date(2026, 11, 14), get_list=lambda d: [item, gone] if d == date(2026, 11, 13) else [], get_zip=get_zip, pause=0)
    assert calls == ["u3"]
    assert fc.load(path)["8306"]["2027"]["interim"] == 48.0


def test_update_keeps_the_file_when_no_day_could_be_fetched(tmp_path):
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"items": {"1111": {"2027": {"annual": 5.0, "t": "2026-11-01", "id": "1"}}}, "seen": {}}))
    before = path.read_text()
    r = fc.update(path, {"1111"}, date(2026, 11, 13), get_list=lambda d: None, get_zip=lambda u: None, pause=0)
    assert r["written"] is False and path.read_text() == before


def test_update_prunes_old_fiscal_years(tmp_path):
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"items": {"1111": {"2020": {"annual": 5.0, "t": "2020-01-01", "id": "1"}}}, "seen": {}}))
    fc.update(path, {"1111"}, date(2026, 11, 13), get_list=lambda d: [], get_zip=lambda u: None, pause=0)
    assert fc.load(path) == {}


def _item(i, day):
    return {"id": str(i), "company_code": "83060", "title": "2027年3月期 第2四半期（中間期）決算短信〔日本基準〕(連結)",
            "pubdate": f"{day} 16:15:00", "url_xbrl": f"u{i}"}


def test_update_stops_at_the_time_budget_and_continues_from_where_it_stopped(tmp_path, monkeypatch):
    """初回(45日分)が、時間の上限で終わらなくても、書いて止まる。次の回は、読み終えた開示を読み直さず、続きを読む"""
    path = tmp_path / "dividend_forecast.json"
    today = date(2026, 11, 16)                      # 月曜
    by_day = {date(2026, 11, 16): [_item(1, "2026-11-16")], date(2026, 11, 13): [_item(2, "2026-11-13")], date(2026, 11, 12): [_item(3, "2026-11-12")]}
    calls = []
    clock = {"t": 0.0}
    monkeypatch.setattr(fc.time, "monotonic", lambda: clock["t"])

    def get_zip(u):
        calls.append(u)
        clock["t"] += 100.0                          # 1件ごとに、100秒かかったことにする
        return zip_of(ixbrl(*Q2))

    get_list = lambda d: by_day.get(d, [])
    r = fc.update(path, {"8306"}, today, get_list=get_list, get_zip=get_zip, pause=0, budget=150)
    assert r["stopped_by_budget"] and len(calls) == 2            # 3件のうち、2件で上限(150秒)を超え、3件目は読まない
    assert json.loads(path.read_text())["backfill_done"] is False
    calls.clear()
    clock["t"] = 0.0
    r = fc.update(path, {"8306"}, today, get_list=get_list, get_zip=get_zip, pause=0, budget=150)
    assert calls == ["u3"] and not r["stopped_by_budget"]        # 読み残した1件だけ(読み終えた2件は、二度読まない)
    assert json.loads(path.read_text())["backfill_done"] is True
    calls.clear()
    fc.update(path, {"8306"}, today, get_list=get_list, get_zip=get_zip, pause=0, budget=150)
    assert calls == []                                           # 終わったあとは、直近の分だけ見る(新しい開示はない)
