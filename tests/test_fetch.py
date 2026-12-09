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
