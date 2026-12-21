import io

import pandas as pd

from pipeline import jpx_sector as js

HTML = '''<a href="/m/a-att/perpbr202610.xlsx">10月</a> <a href="/m/b-att/perpbr202611.xlsx">11月</a>
<a href="/m/c-att/perpbr202501.xlsx">2025年1月</a> <a href="/m/d-att/other.pdf">x</a>'''


def workbook(rows):
    """東証の表と同じ形(4行の見出し + データ)の xlsx を作る"""
    head = [["規模別・業種別 PER・PBR(連結)"] + [None] * 7, ["Average PER and PBR"] + [None] * 7,
            ["年月", "市場区分名", "Section", "種別", "Industry", "会社数", "単純＿PER（倍）", "単純＿PBR（倍）"],
            ["Year/Month", None, None, None, None, "No. of cos.", "Average_PER(times)", "Average_PBR(times)"]]
    buf = io.BytesIO()
    pd.DataFrame(head + rows).to_excel(buf, header=False, index=False)
    return buf.getvalue()


ROWS = [["2026/11", "プライム市場", "Prime", "総合", "Composite", 1534, 17.6, 1.4],
        ["2026/11", "プライム市場", "Prime", "製造業", "Manufacturing", 669, 19.3, 1.4],
        ["2026/11", "プライム市場", "Prime", "28 銀行業", "28 Banks", 69, 15.4, 0.9],
        ["2026/11", "プライム市場", "Prime", "20 電気・ガス業", "20 Electric", 21, 11, 0.8],
        ["2026/11", "グロース市場", "Growth", "28 銀行業", "28 Banks", 0, "－", "－"],
        ["2026/11", "スタンダード市場", "Standard", "25 情報・通信業", "25 Info", 8, "＊", 1.2]]


def test_latest_url_picks_the_newest_month():
    assert js.latest_url(HTML) == "https://www.jpx.co.jp/m/b-att/perpbr202611.xlsx"
    assert js.latest_url("<a href='x'>none</a>") is None


def test_parse_keeps_only_industry_rows_and_cleans_the_numbers():
    d = js.parse(workbook(ROWS))
    assert d["month"] == "2026/11"
    assert set(d["rows"]) == {"プライム", "グロース", "スタンダード"}
    assert d["rows"]["プライム"]["銀行業"] == {"per": 15.4, "pbr": 0.9, "n": 69}      # 番号を外した業種名。合計の行(総合・製造業)は無い
    assert "総合" not in d["rows"]["プライム"] and "製造業" not in d["rows"]["プライム"]
    assert d["rows"]["グロース"]["銀行業"] == {"per": None, "pbr": None, "n": 0}        # 「－」は None
    assert d["rows"]["スタンダード"]["情報・通信業"]["per"] is None                     # 「＊」(1000倍以上)は None


def test_parse_returns_none_for_an_unexpected_sheet():
    buf = io.BytesIO()
    pd.DataFrame([["a", "b"], [1, 2]]).to_excel(buf, header=False, index=False)
    assert js.parse(buf.getvalue()) is None


def test_get_baseline_saves_the_new_one_and_falls_back_to_the_saved_one(tmp_path):
    path = tmp_path / "d" / "jpx_sector.json"
    fresh = {"month": "2026/11", "rows": {"プライム": {"銀行業": {"per": 15.4, "pbr": 0.9, "n": 69}}}}
    assert js.get_baseline(path, lambda: None) is None                          # 取れない・前回も無い
    got = js.get_baseline(path, lambda: dict(fresh))
    assert got["month"] == "2026/11" and got["fetched_on"] and path.exists()
    again = js.get_baseline(path, lambda: None)                                 # 取れない → 前回の保存を使う
    assert again["month"] == "2026/11" and again["rows"] == fresh["rows"]


def test_lookup():
    d = {"rows": {"プライム": {"銀行業": {"per": 1, "pbr": 2, "n": 3}}}}
    assert js.lookup(d, "プライム", "銀行業")["n"] == 3
    assert js.lookup(d, "グロース", "銀行業") is None and js.lookup(d, None, "銀行業") is None and js.lookup(None, "プライム", "銀行業") is None
