import json
from datetime import date

from pipeline import disclosure as d


def test_classify():
    c = d.classify
    assert c("配当予想の修正(増配)のお知らせ") == "up"
    assert c("配当予想の修正（増配）のお知らせ") == "up"           # 全角の括弧
    assert c("期末配当予想の修正(減配)に関するお知らせ") == "down"
    assert c("配当予想の修正(無配)に関するお知らせ") == "down"
    assert c("復配に関するお知らせ") == "up"
    assert c("業績予想及び配当予想の修正に関するお知らせ") == "revise"
    assert c("剰余金の配当に関するお知らせ") == "decide"
    assert c("株主還元方針の変更に関するお知らせ") == "policy"
    assert c("連結子会社からの配当金受領に関するお知らせ") is None   # 受領は除く
    assert c("剰余金の配当(期末配当)の基準日に関するお知らせ") is None
    assert c("決算短信") is None


def test_code4():
    assert d.code4("29140") == "2914"
    assert d.code4("435A0") == "435A"
    assert d.code4("2914") == "2914"


def _payload():
    def it(i, code, title):
        return {"Tdnet": {"id": i, "company_code": code, "company_name": "ＪＴ", "title": title,
                           "pubdate": "2026-12-18 15:30:00", "document_url": "https://x/y.pdf"}}
    return {"items": [it(1, "29140", "配当予想の修正(増配)のお知らせ"), it(2, "99990", "配当予想の修正(増配)のお知らせ"),
                      it(3, "29140", "決算短信"), it(4, "29140", "子会社からの配当金受領に関するお知らせ")]}


def test_parse_only_known_codes_and_dividend_titles():
    got = d.parse(_payload(), {"2914"})
    assert [(x["code"], x["kind"], x["t"]) for x in got] == [("2914", "up", "2026-12-18 15:30")]
    assert got[0]["name"] == "JT"          # 全角は半角にそろえる


def test_merge_dedupes_and_drops_old():
    old = [{"id": "1", "t": "2026-12-01 10:00", "code": "1"}, {"id": "9", "t": "2026-01-01 10:00", "code": "2"}]
    new = [{"id": "1", "t": "2026-12-01 10:00", "code": "1", "kind": "up"}, {"id": "2", "t": "2026-12-18 10:00", "code": "3"}]
    out = d.merge(old, new, date(2026, 12, 21))
    assert [x["id"] for x in out] == ["2", "1"]
    assert out[1].get("kind") == "up"       # 新しい方を優先


def test_update_keeps_previous_when_all_days_fail(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"items": [{"id": "1", "t": "2026-12-18 10:00", "code": "1"}]}))
    r = d.update(p, {"1"}, date(2026, 12, 21), fetch=lambda day, codes: None)
    assert r["written"] is False and json.loads(p.read_text())["items"][0]["id"] == "1"


def test_update_writes_and_skips_weekends(tmp_path):
    p = tmp_path / "d.json"
    seen = []
    def fake(day, codes):
        seen.append(day)
        return [{"id": str(day), "t": f"{day} 10:00", "code": "1", "kind": "up"}]
    r = d.update(p, {"1"}, date(2026, 12, 21), fake)
    assert all(x.weekday() < 5 for x in seen) and r["written"] and r["failed"] == 0
    assert len(json.loads(p.read_text())["items"]) == len(seen)
