import json

from pipeline import config
from pipeline.changes import KEEP_RUNS, build_changes, diff_all, diff_stock


def st(code="1111", label="様子見", warnings=(), to_buy=5.0, y=4.0, by=4.5):
    return {"code": code, "name": "テスト", "signal": {"label": label, "warnings": list(warnings)},
            "metrics": {"to_buy_pct": to_buy, "yield": y, "buy_yield": by}}


def kinds(evs):
    return [e["kind"] for e in evs]


def test_reaching_buy_label_and_label_changes():
    assert kinds(diff_stock(st(label="検討"), st(label="買い時"))) == ["buy"]
    e = diff_stock(st(label="買い時"), st(label="検討"))
    assert kinds(e) == ["label"] and e[0]["up"] is False
    assert diff_stock(st(label="様子見"), st(label="検討"))[0]["up"] is True
    assert diff_stock(st(), st()) == []


def test_new_warnings_only_and_target_reached():
    e = diff_stock(st(warnings=["A"]), st(warnings=["A", "B"]))
    assert kinds(e) == ["warning"] and e[0]["warnings"] == ["B"]
    assert diff_stock(st(warnings=["A"]), st(warnings=["A"])) == []            # 前からある警告は、通知しない
    t = diff_stock(st(to_buy=3.0), st(to_buy=-1.0))
    assert kinds(t) == ["target"]
    assert diff_stock(st(to_buy=-2.0), st(to_buy=-1.0)) == []                   # もともと届いていた
    assert diff_stock(st(to_buy=None), st(to_buy=-1.0)) == []


def test_diff_all_skips_new_and_removed_stocks_and_orders_by_importance():
    prev = [st("1", label="検討"), st("2", warnings=[]), st("3")]
    new = [st("2", warnings=["X"]), st("1", label="買い時"), st("9", label="買い時")]
    assert [(e["code"], e["kind"]) for e in diff_all(prev, new)] == [("1", "buy"), ("2", "warning")]


def test_build_changes_keeps_recent_runs_and_skips_sample_or_missing_previous():
    prev = {"generated": "2026-12-16", "generated_at": "2026-12-16T16:00+09:00", "stocks": [st(label="検討")]}
    new = [st(label="買い時")]
    assert build_changes(None, None, new, "t", "d", False) is None
    assert build_changes({**prev, "sample": True}, None, new, "t", "d", False) is None
    assert build_changes(prev, None, new, "t", "d", True) is None
    c = build_changes(prev, None, new, "2026-12-17T16:00+09:00", "2026-12-17", False)
    assert c["runs"][0]["at"] == "2026-12-17T16:00+09:00" and kinds(c["runs"][0]["events"]) == ["buy"]
    assert c["runs"][0]["prev_at"] == "2026-12-16T16:00+09:00"
    again = build_changes(prev, c, new, "2026-12-17T16:00+09:00", "2026-12-17", False)    # 同じ更新を、二度、数えない
    assert len(again["runs"]) == 1
    c2 = c
    for i in range(KEEP_RUNS + 3):
        c2 = build_changes(prev, c2, new, f"t{i}", "d", False)
    assert len(c2["runs"]) == KEEP_RUNS and c2["runs"][0]["at"] == f"t{KEEP_RUNS + 2}"


def test_write_dataset_records_changes_against_the_previous_file(tmp_path, monkeypatch):
    from datetime import date
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    s_old = {**st(label="検討"), "reasons": [], "signal": {"label": "検討", "warnings": [], "reasons": []}}
    s_new = {**st(label="買い時"), "signal": {"label": "買い時", "warnings": [], "reasons": []}}
    config.write_dataset([s_old], date(2026, 12, 16), sample=False, failed=[], generated_at="a")
    assert not config.CHANGES_PATH.exists()                  # 比べる前回がないので、作らない
    config.write_dataset([s_new], date(2026, 12, 17), sample=False, failed=[], generated_at="b")
    ev = json.loads(config.CHANGES_PATH.read_text())["runs"][0]["events"]
    assert [e["kind"] for e in ev] == ["buy"]
    config.write_dataset([s_old], date(2026, 12, 18), sample=False, failed=[], generated_at="c", track_changes=False)
    assert len(json.loads(config.CHANGES_PATH.read_text())["runs"]) == 1       # 取り直していない再ビルドでは、増やさない
