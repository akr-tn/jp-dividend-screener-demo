import json

from pipeline import config
from pipeline.changes import KEEP_RUNS, build_changes, cut_state, diff_all, diff_stock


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


def test_every_event_carries_the_reason_from_the_numbers_that_moved():
    prev = st(label="検討")
    prev["signal"].update(score=60, categories=[{"key": "yield", "label": "利回り", "score": 5}, {"key": "valuation", "label": "割安", "score": 8}])
    prev["metrics"].update(price=1000.0, ttm_dividend=40.0)
    new = st(label="買い時", warnings=["減配"])
    new["signal"].update(score=72, categories=[{"key": "yield", "label": "利回り", "score": 11}, {"key": "valuation", "label": "割安", "score": 9}])
    new["metrics"].update({"price": 900.0, "ttm_dividend": 44.0, "yield": 4.89})
    new["quality"] = True
    evs = diff_stock(prev, new)
    assert {e["kind"] for e in evs} == {"buy", "warning"}
    for e in evs:
        assert e["why"][0] == "総合点 60→72"
        assert "利回り +6点" in e["why"] and "割安 +1点" in e["why"]
        assert "株価 -10.0%(1,000→900円)" in e["why"]
        assert "年間配当 +10.0%(40→44円)" in e["why"] and "優良銘柄に追加" in e["why"]
    assert diff_stock(st(), st()) == []                                         # 変化がなければ、通知も、理由もない


def test_cut_risk_changes_are_noticed_with_direction():
    def r(level, pts):
        d = st(); d["cut_risk"] = {"level": level, "pts": pts, "checks": 6}; return d
    e = diff_stock(r("低", 1), r("中", 3))
    assert kinds(e) == ["risk"] and e[0]["risk_from"] == "低" and e[0]["risk_to"] == "中" and e[0]["worse"] is True and e[0]["risk_pts"] == [1, 3]
    assert diff_stock(r("高", 5), r("中", 3))[0]["worse"] is False
    assert diff_stock(r("低", 0), r("低", 1)) == []                              # 同じレベルのまま(点だけ動いた)は、通知しない
    assert diff_stock(r(None, 0), r("高", 5)) == [] and diff_stock(r("低", 0), r(None, 0)) == []   # 判定不可との行き来は、変化に数えない
    assert diff_stock(st(), r("高", 5)) == []                                    # 前回に、減配リスクがない(古いデータ)


def test_risk_events_sort_after_warnings_and_before_label_changes():
    a, b = st(code="1111", label="様子見"), st(code="1111", label="検討", warnings=["W"])
    a["cut_risk"] = {"level": "低", "pts": 0, "checks": 5}; b["cut_risk"] = {"level": "高", "pts": 5, "checks": 5}
    assert kinds(diff_all([a], [b])) == ["warning", "risk", "label"]


def test_new_dividend_cut_is_notified_once():
    def s(watch=True, **m):
        return {"code": "1111", "name": "A", "watch": watch, "metrics": {"dividend_last": "2026-09-29", "ttm_dividend": 50, "fy_dividend": 50, **m}}

    ok, cut = s(), s(est_src="company", est_dividend=40)
    ev = [e for e in diff_stock(ok, cut) if e["kind"] == "cut"]
    assert len(ev) == 1 and ev[0]["reason"].startswith("減配予想: ")
    assert not [e for e in diff_stock(cut, cut) if e["kind"] == "cut"]              # 続いている間は、出し直さない
    other = [e for e in diff_stock(ok, s(False, ttm_dividend=0)) if e["kind"] == "cut"]      # ウォッチ外も記録する(保有しているかもしれない)
    assert len(other) == 1 and other[0]["push"] is False and ev[0]["push"] is True            # Discord に送るのは、ウォッチ銘柄だけ
    assert cut_state(s(ttm_dividend=0))[0] == "無配"
