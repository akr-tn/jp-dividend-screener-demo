import json
from datetime import date

from pipeline import config
from pipeline.livecheck import evaluate, snapshot, tier_of, update_log


def st(code, label="様子見", quality=False, price=100.0):
    return {"code": code, "quality": quality, "signal": {"label": label, "warnings": []}, "metrics": {"price": price}}


def test_tier_of_separates_selected_from_plain_buy():
    assert tier_of(st("1", "買い時", True)) == "q" and tier_of(st("1", "買い時")) == "b"
    assert [tier_of(st("1", l)) for l in ("検討", "様子見", "見送り")] == ["c", "w", "x"]


def test_snapshot_skips_stocks_without_price():
    sn = snapshot("2026-12-01", [st("1"), st("2", price=None)])
    assert list(sn["s"]) == ["1"] and sn["s"]["1"] == ["w", 100.0]


def test_update_log_records_weekly_and_caps_length():
    log = update_log(None, "2026-12-01", [st("1")])
    assert len(log["snapshots"]) == 1
    assert len(update_log(log, "2026-12-03", [st("1")])["snapshots"]) == 1        # 6日未満は、記録しない
    assert len(update_log(log, "2026-12-08", [st("1")])["snapshots"]) == 2
    big = {"snapshots": [{"d": f"2020-01-{i % 28 + 1:02d}", "s": {}} for i in range(130)]}
    assert len(update_log(big, "2026-12-08", [st("1")])["snapshots"]) == 120


def test_evaluate_groups_returns_by_tier_and_uses_the_latest_old_enough_snapshot():
    stocks0 = [st("1", "買い時", price=100), st("2", "様子見", price=100), st("3", "見送り", price=100), st("4", "検討", price=100)]
    log = {"snapshots": [snapshot("2026-06-01", stocks0), snapshot("2026-09-10", stocks0)]}
    now = [st("1", price=120), st("2", price=100), st("3", price=90), st("4", price=110)]
    r = evaluate(log, now, "2026-12-17")
    h30, h90, h180 = r["horizons"]
    assert h30["snapshot"] == "2026-09-10" and h90["snapshot"] == "2026-09-10"   # 98日前。90日以上前の、最も新しい記録
    assert h180["snapshot"] == "2026-06-01"
    g = h90["groups"]
    assert g["候補"]["mean"] == 20.0 and g["様子見"]["mean"] == 0.0 and g["見送り"]["mean"] == -10.0 and g["注目"]["mean"] == 10.0
    assert h90["buy_gap"] == round(20.0 - (10.0 + 0.0 - 10.0) / 3, 2)
    assert r["snapshots"] == 2 and r["first"] == "2026-06-01"


def test_evaluate_ignores_split_like_jumps_and_handles_no_history():
    log = {"snapshots": [snapshot("2026-06-01", [st("1", price=100), st("2", price=100)])]}
    r = evaluate(log, [st("1", price=1000), st("2", price=110)], "2026-12-17")        # 1銘柄は+900%(分割の疑い)
    assert r["horizons"][2]["all"]["n"] == 1
    assert evaluate(None, [], "2026-12-17")["horizons"][0]["snapshot"] is None


def test_write_dataset_writes_live_files(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    s = {**st("1"), "name": "x", "signal": {"label": "様子見", "warnings": [], "reasons": []}}
    config.write_dataset([s], date(2026, 12, 17), sample=False, failed=[], generated_at="a")
    assert json.loads(config.LIVE_LOG_PATH.read_text())["snapshots"][0]["d"] == "2026-12-17"
    assert json.loads(config.LIVE_CHECK_PATH.read_text())["snapshots"] == 1
    config.LIVE_LOG_PATH.unlink()
    config.write_dataset([s], date(2026, 12, 18), sample=True, failed=[], generated_at="b")      # サンプルでは、記録しない
    assert not config.LIVE_LOG_PATH.exists()
