import pytest

from pipeline import config, etf, fetch, reit


@pytest.fixture(autouse=True)
def isolate_etf(tmp_path, monkeypatch):
    """どのテストも、米国ETFの取得(ネットワーク)と、ETFのファイル(public/data/etfs.json・cache)には触れない。
    ETFの処理そのものを試すテスト(test_etf.py)は、必要なものを、自分で差し替える。"""
    monkeypatch.setattr(config, "ETF_DATA_PATH", tmp_path / "etfs.json")
    monkeypatch.setattr(config, "ETF_RAW_PATH", tmp_path / "etf_raw.json.gz")
    monkeypatch.setattr(config, "REIT_DATA_PATH", tmp_path / "reits.json")
    monkeypatch.setattr(config, "CHANGES_PATH", tmp_path / "changes.json")
    monkeypatch.setattr(config, "LIVE_LOG_PATH", tmp_path / "live_log.json")
    monkeypatch.setattr(config, "LIVE_CHECK_PATH", tmp_path / "live_check.json")
    monkeypatch.setattr(config, "REIT_RAW_PATH", tmp_path / "reit_raw.json.gz")
    monkeypatch.setenv("FETCH_WORKERS", "1")     # 取得は、順番に(結果の並びと、呼ばれた順を、決まったものにする)
    monkeypatch.setenv("FETCH_DELAY", "0")
    monkeypatch.setattr(fetch, "run_etf", lambda: False)
    monkeypatch.setattr(fetch, "run_reit", lambda: False)
    monkeypatch.setattr(etf, "fetch_vix_retry", lambda *a, **k: None)     # VIXも、ネットワークには繋がない(VIXの欄なし)
    monkeypatch.setattr(etf, "fetch_fx_retry", lambda *a, **k: None)      # 為替も、ネットワークには繋がない(円の表示なし)
