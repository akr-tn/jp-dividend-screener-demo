import time

import pytest

from pipeline import breakdown, config, disclosure, etf, fetch, forecast, jpx_sector, reit, yahoo


class _NoSleepTime:
    """time モジュールの代わり。待つ(sleep)だけ、しない。ほかは、本物の time と同じ。
    取得のやり直し(2秒・5秒・…)を、本物に待つと、テストが数十秒、遅くなる。共有の time.sleep は、test_parallel が使うので、触らない"""
    def __getattr__(self, name):
        return getattr(time, name)

    def sleep(self, seconds):
        pass


@pytest.fixture(autouse=True)
def isolate_etf(tmp_path, monkeypatch):
    """どのテストも、米国ETFの取得(ネットワーク)と、ETFのファイル(public/data/etfs.json・cache)には触れない。
    ETFの処理そのものを試すテスト(test_etf.py)は、必要なものを、自分で差し替える。"""
    monkeypatch.setattr(config, "ETF_DATA_PATH", tmp_path / "etfs.json")
    monkeypatch.setattr(config, "ETF_RAW_PATH", tmp_path / "etf_raw.json.gz")
    monkeypatch.setattr(config, "REIT_DATA_PATH", tmp_path / "reits.json")
    monkeypatch.setattr(config, "CHANGES_PATH", tmp_path / "changes.json")
    monkeypatch.setattr(config, "NOTIFY_STATE_PATH", tmp_path / "notify_state.json")
    monkeypatch.setattr(config, "LIVE_DIR", tmp_path / "live")
    monkeypatch.setattr(config, "LIVE_CHECK_PATH", tmp_path / "live_check.json")
    monkeypatch.setattr(config, "REIT_RAW_PATH", tmp_path / "reit_raw.json.gz")
    monkeypatch.setattr(fetch, "DISCLOSURE_PATH", tmp_path / "disclosures.json")
    monkeypatch.setattr(disclosure, "fetch_day", lambda *a, **k: None)     # 配当の発表(適時開示)も、ネットワークには繋がない
    monkeypatch.setattr(fetch, "FORECAST_PATH", tmp_path / "dividend_forecast.json")   # 会社予想の配当(決算短信)も、実際のファイルには触れず、ネットワークにも繋がない
    monkeypatch.setattr(fetch, "BREAKDOWN_PATH", tmp_path / "dividend_breakdown.json")
    monkeypatch.setattr(breakdown, "read_pdfs", lambda *a, **k: None)
    monkeypatch.setattr(forecast, "fetch_list", lambda *a, **k: None)
    monkeypatch.setattr(jpx_sector, "fetch", lambda *a, **k: None)         # 東証の業種別PER・PBRも、ネットワークには繋がない(基準なし)
    monkeypatch.setattr(fetch, "JPX_SECTOR_PATH", tmp_path / "jpx_sector.json")
    for mod in (yahoo, etf, reit, forecast, breakdown, disclosure, fetch):    # 取得のやり直しの待ちは、しない(個別に差し替えるテストは、そのまま動く)
        monkeypatch.setattr(mod, "time", _NoSleepTime())
    monkeypatch.setenv("FETCH_WORKERS", "1")     # 取得は、順番に(結果の並びと、呼ばれた順を、決まったものにする)
    monkeypatch.setenv("FETCH_DELAY", "0")
    monkeypatch.setattr(fetch, "run_etf", lambda: False)
    monkeypatch.setattr(fetch, "run_reit", lambda: False)
    monkeypatch.setattr(etf, "fetch_vix_retry", lambda *a, **k: None)     # VIXも、ネットワークには繋がない(VIXの欄なし)
    monkeypatch.setattr(etf, "fetch_fx_retry", lambda *a, **k: None)      # 為替も、ネットワークには繋がない(円の表示なし)
