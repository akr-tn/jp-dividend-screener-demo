"""一覧(stocks.json)と、銘柄ごとの詳細(stock/<コード>.json)への分割。"""
import copy
import json
from datetime import date

import pytest

from pipeline import config


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    return tmp_path


def stock(code, **over):
    s = {"code": code, "name": f"銘柄{code}", "sector": "卸売業", "quality": False, "policy": "", "updated": "2026-12-14",
         "metrics": {"price": 1000.0, "yield": 3.5},
         "signal": {"score": 61, "label": "候補", "raw_score": 61, "reasons": [{"text": "利回り", "ok": True, "category": "yield"}],
                    "categories": [{"key": "yield", "score": 3, "max": 15}], "warnings": [], "gate": {"passed": True}},
         "annual_dividends": [{"year": 2025, "dividend": 35.0}], "dividend_check": {"from": 2020, "to": 2025, "periods": 6, "skipped": [], "dropped": None, "note": None},
         "dividend_est": {"fy": 2027, "fy_end": "2027-03-31", "confirmed": 25.0, "remaining": 35.0, "est": 60.0, "n_confirmed": 1, "n_remaining": 1, "prior_irregular": False},
         "yield_history": [["2026-01-31", 3.4]], "price_history": [["2026-01-31", 990.0]],
         "financials": [{"year": 2025, "revenue": 1}], "quarters": [{"q": "2026Q3"}], "business": "Trading", "industry_en": "Conglomerates",
         "earnings": None, "website": "https://example.com", "employees": 1234, "extras": {"fwd_per": 10.0}, "trends": [{"year": 2024, "revenue": 1.0}],
         "more": {"fy": "2025-03-31", "v": {"gross_margin": 30.0}},
         "technical": {"now": {"dev25": 1.5}, "ma": {"d25": [990.0]}, "macd": {"n": 1, "macd": [1.0], "signal": [0.5], "hist": [0.5]}}}
    s.update(over)
    return s


def test_split_detail_moves_only_the_heavy_fields_and_the_reasons():
    s = stock("8058")
    before = copy.deepcopy(s)
    lite, detail = config.split_detail(s)
    assert s == before                                                    # 元の辞書は、変えない
    for k in config.DETAIL_FIELDS:
        assert k not in lite
    assert "reasons" not in lite["signal"] and lite["signal"]["score"] == 61 and lite["signal"]["categories"]   # 点数・観点別は、一覧に残す
    assert lite["code"] == "8058" and lite["metrics"] == {"price": 1000.0, "yield": 3.5}
    assert set(detail) == set(config.DETAIL_FIELDS) | {"reasons"}
    assert detail["reasons"] == [{"text": "利回り", "ok": True, "category": "yield"}] and detail["business"] == "Trading"


def test_split_detail_tolerates_missing_optional_fields():
    s = stock("8058")
    for k in ("quarters", "business", "extras", "trends", "website", "industry_en", "employees", "more", "technical", "dividend_est", "earnings"):
        del s[k]
    lite, detail = config.split_detail(s)
    assert set(detail) == {"annual_dividends", "dividend_check", "yield_history", "price_history", "financials", "reasons"}
    s["signal"].pop("reasons")
    assert config.split_detail(s)[1]["reasons"] == []


def test_write_dataset_writes_a_light_list_and_one_file_per_stock(out):
    config.write_dataset([stock("8058"), stock("285A")], date(2026, 12, 14), sample=False, failed=["9999"])
    lst = json.loads((out / "stocks.json").read_text())
    assert [s["code"] for s in lst["stocks"]] == ["8058", "285A"] and lst["failed"] == ["9999"] and lst["generated"] == "2026-12-14"
    assert all("price_history" not in s and "reasons" not in s["signal"] for s in lst["stocks"])
    files = sorted(p.name for p in (out / "stock").glob("*.json"))
    assert files == ["285A.json", "8058.json"]                            # 英字を含むコードも、そのまま
    d = json.loads((out / "stock" / "8058.json").read_text())
    assert d["price_history"] == [["2026-01-31", 990.0]] and d["reasons"][0]["text"] == "利回り"


def test_write_dataset_removes_files_of_stocks_that_dropped_out(out):
    config.write_dataset([stock("8058"), stock("9433")], date(2026, 12, 14), sample=False, failed=[])
    (out / "stock" / "note.txt").write_text("消さない(.json だけを消す)")
    config.write_dataset([stock("8058")], date(2026, 12, 15), sample=False, failed=[])
    assert sorted(p.name for p in (out / "stock").glob("*.json")) == ["8058.json"]
    assert (out / "stock" / "note.txt").exists()


def test_the_list_is_much_lighter_than_the_full_data(out):
    stocks = [stock(f"{1000 + i}", price_history=[[f"2020-01-{d:02d}", 1000.0 + d] for d in range(1, 29)] * 20) for i in range(30)]
    config.write_dataset(stocks, date(2026, 12, 14), sample=False, failed=[])
    full = len(json.dumps({"stocks": stocks}, ensure_ascii=False, separators=(",", ":")))
    assert (out / "stocks.json").stat().st_size < full / 3


def test_split_detail_keeps_only_the_level_in_the_list_and_moves_the_reasons_to_the_detail():
    s = stock("8058")
    s["cut_risk"] = {"level": "中", "pts": 2, "checks": 5, "factors": [{"id": "payout", "text": "配当性向が85%と高い", "pts": 2}]}
    lite, detail = config.split_detail(s)
    assert lite["cut_risk"] == {"level": "中", "pts": 2, "checks": 5}
    assert detail["cut_risk_factors"] == [{"id": "payout", "text": "配当性向が85%と高い", "pts": 2}]


def test_split_detail_moves_the_data_quality_items_to_the_detail():
    s = stock("8058")
    s["data_quality"] = {"level": "注意", "warns": 1, "missing": 0, "items": [{"id": "drift", "text": "ずれ", "sev": "warn"}]}
    lite, detail = config.split_detail(s)
    assert lite["data_quality"] == {"level": "注意", "warns": 1, "missing": 0}
    assert detail["data_quality_items"] == [{"id": "drift", "text": "ずれ", "sev": "warn"}]
