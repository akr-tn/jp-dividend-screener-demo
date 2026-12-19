import json

import pytest

from pipeline import config, fetch, screen, yahoo
from pipeline.fetch import resolve_mock


def test_resolve_mock_env_overrides_config():
    assert resolve_mock({"use_mock": True}, env="") is True            # 空なら設定に従う
    assert resolve_mock({"use_mock": False}, env="") is False
    assert resolve_mock({}, env="") is False                           # 設定がなければ実データ
    assert resolve_mock({"use_mock": False}, env="true") is True       # 環境変数が優先
    assert resolve_mock({"use_mock": True}, env="false") is False
    assert resolve_mock({"use_mock": True}, env="config") is True      # 手動実行の「config」は設定に従う
    assert resolve_mock({"use_mock": False}, env=" TRUE ") is True


def test_resolve_mock_reads_environment(monkeypatch):
    monkeypatch.setenv("USE_MOCK", "true")
    assert resolve_mock({"use_mock": False}) is True
    monkeypatch.delenv("USE_MOCK")
    assert resolve_mock({"use_mock": True}) is True


def test_mock_mode_writes_sample_without_touching_network(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("モックでは外部へ接続しない")
    monkeypatch.setattr(screen, "load_universe", boom)
    monkeypatch.setattr(screen, "screen_stats", boom)
    monkeypatch.setattr(yahoo, "fetch", boom)
    monkeypatch.setattr(fetch, "fetch_retry", boom)
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    monkeypatch.setenv("USE_MOCK", "true")
    fetch.main()
    out = json.loads((tmp_path / "stocks.json").read_text())
    assert out["mock"] is True and out["sample"] is True and len(out["stocks"]) > 0
    assert out["quality_criteria"] and "quality" in out["stocks"][0]


def test_live_mode_does_not_use_mock(tmp_path, monkeypatch):
    """USE_MOCK=false なら、設定が use_mock: true でも実データの経路に進む(ここでは候補取得を失敗させて確認)。"""
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    monkeypatch.setattr(fetch, "load_screening", lambda: {"use_mock": True})
    monkeypatch.setattr(fetch, "candidates", lambda: (_ for _ in ()).throw(RuntimeError("live path")))
    monkeypatch.setenv("USE_MOCK", "false")
    with pytest.raises(RuntimeError, match="live path"):
        fetch.main()


def test_refill_info_retries_only_the_stocks_without_info(monkeypatch):
    monkeypatch.setenv("FETCH_DELAY", "0")
    resets = []
    monkeypatch.setattr(fetch.yahoo, "reset_auth", lambda force=False: resets.append(force) or True)
    calls = []

    def refill(raw):
        calls.append(raw["code"])
        return {**raw, "fundamentals": {"market_cap": 9.0}} if raw["code"] == "1928" else raw     # 2つめは、取り直しても、空
    monkeypatch.setattr(fetch.yahoo, "refill_info", refill)
    rec = lambda c, cap: {"tk": {"code": c}, "raw": {"code": c, "fundamentals": {"market_cap": cap}}}
    records = [rec("1111", 1.0e9), rec("1928", None), rec("2222", None)]
    out, empty, still = fetch.refill_info(records)
    assert empty == 2 and still == ["2222"] and sorted(calls) == ["1928", "2222"]           # 取れている銘柄は、取り直さない
    assert [r["raw"]["fundamentals"]["market_cap"] for r in out] == [1.0e9, 9.0, None] and resets == [True]
    assert records[1]["raw"]["fundamentals"]["market_cap"] is None                          # 元の記録は、変えない
    assert fetch.refill_info([rec("1111", 1.0)]) == ([rec("1111", 1.0)], 0, [])             # 全部取れていれば、何もしない
