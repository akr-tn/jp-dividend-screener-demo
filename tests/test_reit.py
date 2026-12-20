import json
from datetime import date, timedelta

import pytest

from pipeline import config, fetch, rawcache, reit
from tests.test_etf import raw_etf

TODAY = date(2026, 12, 10)
INFO = {"longName": "Test REIT Inc.", "industry": "REIT - Residential", "currency": "JPY", "marketCap": 3e11, "priceToBook": 1.234,
        "trailingPE": 20.56, "navPrice": None, "totalAssets": None}


@pytest.fixture(autouse=True)
def fixed_extras(monkeypatch):
    """reits.json の extras(東証REIT指数のETF)は、増えることがある。テストは、1343だけの固定の設定で動かす"""
    real = config.load_reits()
    cfg = {**real, "extras": [e for e in real["extras"] if e["symbol"] == "1343"]}
    monkeypatch.setattr(config, "load_reits", lambda: cfg)


def raw_reit(code="8951", name="テスト投資法人", group=None, info=None, **kw):
    r = raw_etf(price=100000.0, quarterly=1500.0, **kw)
    meta = {"code": code, "name": name, "group": group, "src": "jpx"}
    return {**r, "symbol": f"{code}.T", "meta": meta, "info": info if info is not None else dict(INFO)}


def test_group_of_maps_yahoo_industry_to_japanese_groups():
    assert reit.group_of("REIT - Office") == "オフィス"
    assert reit.group_of("REIT - Residential") == "住宅"
    assert reit.group_of("REIT - Industrial") == "物流・産業"
    assert reit.group_of("REIT - Retail") == "商業・生活"
    assert reit.group_of("REIT - Hotel & Motel") == "ホテル・複合"
    assert reit.group_of("REIT - Diversified") == "ホテル・複合"
    assert reit.group_of("REIT - Healthcare Facilities") == "ヘルスケア"
    assert reit.group_of("Utilities - Renewable") == "インフラ・その他"     # 上のどれでもない(インフラファンドなど)
    assert reit.group_of(None) == "インフラ・その他"


def test_build_adds_reit_fields_and_uses_jpx_name():
    out = reit.build(raw_reit(), TODAY)
    m = out["metrics"]
    assert out["symbol"] == "8951" and out["name"] == "テスト投資法人" and out["group"] == "住宅"
    assert m["market_cap"] == 3e11 and m["pbr"] == 1.23 and m["per"] == 20.6
    assert m["aum"] is None and out["jpy"] is None            # 円建てなので、為替の換算はない
    assert out["technical"]["now"]["ma25"] == 100000 and len(out["technical"]["ma"]["d75"]) == len(out["price_history"])   # テクニカルは、円建てのまま
    assert m["price"] == 100000.0 and m["yield"] == pytest.approx(6.0)   # 1500円 × 年4回 ÷ 10万円


def test_extras_group_wins_over_industry_and_etf_uses_total_assets_as_size():
    info = {"longName": "NEXT FUNDS REIT INDEX ETF", "industry": None, "currency": "JPY", "marketCap": None, "totalAssets": 5e11}
    out = reit.build(raw_reit("1343", "東証REIT指数連動ETF", group="REIT指数ETF", info=info), TODAY)
    assert out["group"] == "REIT指数ETF"
    assert out["metrics"]["market_cap"] == 5e11            # ETFは時価総額がないので、純資産を、規模として出す


def test_missing_info_keeps_none_without_crashing():
    out = reit.build(raw_reit(info={}), TODAY)
    m = out["metrics"]
    assert m["market_cap"] is None and m["pbr"] is None and m["per"] is None


def test_sample_dataset_has_all_groups_and_the_index_etf(tmp_path):
    reit.main()
    d = json.loads(config.REIT_DATA_PATH.read_text())
    assert d["sample"] is True and not d["mock"]
    assert {r["group"] for r in d["reits"]} == {g["name"] for g in d["groups"]}
    assert any(r["symbol"] == "1343" for r in d["reits"])
    assert all(r["jpy"] is None for r in d["reits"])


@pytest.fixture
def fake_jpx(monkeypatch):
    """JPXの一覧(2銘柄)と、Yahooの取得を、差し替える。取得したコードを記録する。"""
    fetched = []
    monkeypatch.setattr(reit, "screen_reits", lambda: [("8951", "日本ビルファンド投資法人"), ("3226", "三井不動産アコモデーションファンド投資法人")])
    monkeypatch.setattr(reit, "fetch_retry", lambda code, meta, tries=3: fetched.append(code) or raw_reit(code, meta["name"], group=meta.get("group")))
    monkeypatch.setattr(reit.time, "sleep", lambda s: None)
    return fetched


def test_full_run_fetches_listed_reits_plus_extras_and_writes_both_files(fake_jpx):
    assert reit.run(refresh=True, today=TODAY) is True
    assert sorted(fake_jpx) == ["1343", "3226", "8951"]       # JPXの一覧 + reits.json の extras(1343)
    d = json.loads(config.REIT_DATA_PATH.read_text())
    assert [r["symbol"] for r in d["reits"]] == ["1343", "3226", "8951"] and d["sample"] is False
    assert next(r for r in d["reits"] if r["symbol"] == "1343")["group"] == "REIT指数ETF"
    assert rawcache.load(config.REIT_RAW_PATH) is not None


def test_reuse_does_not_refetch_and_does_not_ask_jpx(fake_jpx, monkeypatch):
    reit.run(refresh=True, today=TODAY)
    fake_jpx.clear()
    monkeypatch.setattr(reit, "screen_reits", lambda: pytest.fail("再計算のとき、JPXの一覧は取り直さない"))
    assert reit.run(refresh=False) is False                   # 取得なし = キャッシュは保存し直さない
    assert fake_jpx == []
    assert len(json.loads(config.REIT_DATA_PATH.read_text())["reits"]) == 3


def test_reuse_fetches_only_a_newly_added_extra(fake_jpx, monkeypatch):
    reit.run(refresh=True, today=TODAY)
    fake_jpx.clear()
    cfg = config.load_reits()
    cfg["extras"].append({"symbol": "9999", "name": "追加ETF", "group": "REIT指数ETF"})
    monkeypatch.setattr(config, "load_reits", lambda: cfg)
    assert reit.run(refresh=False) is True
    assert fake_jpx == ["9999"]


def test_removed_extra_disappears_on_reuse(fake_jpx, monkeypatch):
    reit.run(refresh=True, today=TODAY)
    cfg = {**config.load_reits(), "extras": []}
    monkeypatch.setattr(config, "load_reits", lambda: cfg)
    reit.run(refresh=False)
    assert [r["symbol"] for r in json.loads(config.REIT_DATA_PATH.read_text())["reits"]] == ["3226", "8951"]


def test_failed_reit_is_listed_and_others_still_written(fake_jpx, monkeypatch):
    def flaky(code, meta, tries=3):
        if code == "3226":
            raise RuntimeError("no data")
        return raw_reit(code, meta["name"], group=meta.get("group"))
    monkeypatch.setattr(reit, "fetch_retry", flaky)
    reit.run(refresh=True, today=TODAY)
    d = json.loads(config.REIT_DATA_PATH.read_text())
    assert d["failed"] == ["3226"] and sorted(r["symbol"] for r in d["reits"]) == ["1343", "8951"]


def test_run_reit_swallows_errors_so_stocks_are_still_built(monkeypatch):
    monkeypatch.undo()                                         # conftest の差し替え(run_reit)を戻して、本物を試す
    monkeypatch.setattr(reit, "run", lambda refresh: (_ for _ in ()).throw(RuntimeError("boom")))
    assert fetch.run_reit() is False


def test_reit_index_etfs_are_in_extras_and_not_in_the_stock_watchlist():
    extras = json.loads(config.REITS_PATH.read_text())["extras"]      # 実際の設定(固定の差し替えを通さない)
    assert {"1343", "1488", "2556"} <= {e["symbol"] for e in extras}
    assert all(e["group"] == "REIT指数ETF" for e in extras)
    codes = {e["symbol"] for e in extras}
    assert all(t["code"] not in codes for t in config.load_tickers())   # 株のウォッチと、重ならない(同じ銘柄を2回取らない)
