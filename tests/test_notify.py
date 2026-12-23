"""終値で判定・2営業日の確認・重複を出さない・Discordへの送信。"""
import json

import pytest

from pipeline import config, fetch, notify
from pipeline.changes import build_changes, confirm_tiers


def st(code="1111", label="様子見", day="2026-12-21", quality=False, watch=False, score=60, warnings=(), **m):
    return {"code": code, "name": "テスト", "quality": quality, "watch": watch, "signal": {"label": label, "score": score, "warnings": list(warnings)},
            "metrics": {"price": 1000.0, "price_date": day, "yield": 4.0, **m}}


# ---- 場中の値を使わない
def test_intraday_price_is_dropped_only_before_the_close():
    rec = lambda *ds: [{"tk": {}, "raw": {"prices": [[d, 1.0] for d in ds]}}]
    last = lambda r: r[0]["raw"]["prices"][-1][0]
    assert last(fetch.drop_intraday(rec("2026-12-22", "2026-12-23"), "2026-12-23T14:50+09:00")) == "2026-12-22"
    assert last(fetch.drop_intraday(rec("2026-12-22", "2026-12-23"), "2026-12-23T16:17+09:00")) == "2026-12-23"
    assert last(fetch.drop_intraday(rec("2026-12-21", "2026-12-22"), "2026-12-23T01:42+09:00")) == "2026-12-22"   # 日付が変わったあとの実行
    assert last(fetch.drop_intraday(rec("2026-12-23"), "2026-12-23T10:00+09:00")) == "2026-12-23"                  # 1日しかなければ、空にしない


# ---- 2営業日の確認
def run(state, prev, new):
    return confirm_tiers([prev], [new], state)


def test_a_new_tier_is_confirmed_on_the_second_trading_day():
    state = {}
    a, b, c = st(day="2026-12-18"), st(label="買い時", quality=True, day="2026-12-21"), st(label="買い時", quality=True, day="2026-12-22")
    assert run(state, a, b) == []
    assert run(state, b, b) == []                                  # 同じ終値での、もう一度の更新は、2日目に数えない
    got = run(state, b, c)
    assert [(t["from"], t["to"]) for t in got] == [("w", "q")]
    assert run(state, c, st(label="買い時", quality=True, day="2026-12-23")) == []   # 続いている間は、出し直さない


def test_going_back_and_forth_is_never_reported():
    state, prev = {}, st(day="2026-12-01")
    for i, lab in enumerate(["検討", "様子見"] * 4):
        new = st(label=lab, day=f"2026-12-{i + 2:02d}")
        assert run(state, prev, new) == []
        prev = new


def test_changes_do_not_repeat_the_same_kind_of_warning():
    w = lambda n: f"1日平均売買代金が{n}万円と小さく、売買しにくい可能性があります"
    ds = lambda s: {"generated": "d", "generated_at": "t", "stocks": [s]}
    c = build_changes(ds(st(warnings=[w(839)])), None, [st(warnings=[w(842)])], "t1", "d", False)
    assert c["runs"][0]["events"] == []
    c = build_changes(ds(st()), c, [st(warnings=[w(990)])], "t2", "d", False)
    assert [e["kind"] for e in c["runs"][0]["events"]] == ["warning"]
    c = build_changes(ds(st()), c, [st(warnings=[w(980)])], "t3", "d", False)      # 境目での出入り。残っている履歴にあれば、出さない
    assert c["runs"][0]["events"] == []
    c = build_changes(ds(st()), c, [st(warnings=["直近の決算期の純利益がマイナス(赤字)です"])], "t4", "d", False)
    assert len(c["runs"][0]["events"]) == 1


def test_a_target_already_reported_is_not_repeated():
    ds = lambda s: {"generated": "d", "generated_at": "t", "stocks": [s]}
    far, near = st(to_buy_pct=0.5, buy_yield=4.0), st(to_buy_pct=-0.1, buy_yield=4.0)
    c = build_changes(ds(far), None, [near], "t1", "d", False)
    assert [e["kind"] for e in c["runs"][0]["events"]] == ["target"]
    assert build_changes(ds(far), c, [near], "t2", "d", False)["runs"][0]["events"] == []


# ---- 送る内容
def test_queue_takes_picks_and_watched_candidates_and_cuts():
    stocks = [st("1", "買い時", quality=True), st("2", "買い時"), st("3", "買い時", watch=True), st("4", watch=True)]
    tr = [{"code": c, "from": "c", "to": t} for c, t in (("1", "q"), ("2", "b"), ("3", "b"), ("4", "w"))]
    state = {}
    notify.queue(state, tr, [{"code": "4", "name": "テスト", "kind": "cut", "reason": "減配予想: 100円"}, {"code": "2", "kind": "warning"}], stocks)
    assert [(i["type"], i["code"]) for i in state["outbox"]] == [("buy", "1"), ("buy", "3"), ("cut", "4")]


def test_disclosed_cut_is_queued_once_for_watched_or_candidate_stocks():
    d = lambda i, code, kind="down", t="2026-12-22 15:00": {"id": i, "code": code, "name": "A", "title": "配当予想の修正(減配)", "kind": kind, "t": t, "url": "https://x"}
    stocks, state = [st("1", watch=True), st("2"), st("3", "買い時")], {}
    items = [d("a", "1"), d("b", "2"), d("c", "3"), d("e", "1", "up"), d("f", "1", t="2026-12-01 15:00")]
    notify.queue_disclosures(state, items, stocks, "2026-12-23")
    assert [i["code"] for i in state["outbox"]] == ["1", "3"]
    notify.queue_disclosures(state, items, stocks, "2026-12-23")
    assert len(state["outbox"]) == 2


HOOK = "https://discord.com/api/webhooks/1/secret-token"


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "s.json"
    state = {}
    notify.queue(state, [{"code": "1", "from": "c", "to": "q"}], [], [st("1", "買い時", quality=True, nocut_years=14, payout=37.7)])
    notify.save(p, state)
    return p


def test_send_posts_and_empties_the_outbox(path):
    sent = []
    assert notify.send(path, HOOK, "https://site.example/", post=lambda u, b: sent.append((u, b))) == 1
    assert sent[0][0] == HOOK and "テスト" in sent[0][1]["content"] and "https://site.example/#1" in sent[0][1]["content"]
    assert "非減配14年" in sent[0][1]["content"] and sent[0][1]["allowed_mentions"] == {"parse": []}
    assert notify.load(path)["outbox"] == []
    assert notify.send(path, HOOK, "", post=lambda u, b: pytest.fail("空なら送らない")) == 0


def test_a_failed_send_is_kept_for_the_next_run_and_never_prints_the_secret(path, capsys):
    def boom(u, b):
        raise OSError(f"cannot reach {u}")
    assert notify.send(path, HOOK, "", post=boom) == 0
    assert len(notify.load(path)["outbox"]) == 1 and "secret-token" not in capsys.readouterr().out


def test_without_a_webhook_nothing_piles_up(path):
    assert notify.send(path, "", "", post=lambda u, b: pytest.fail("送らない")) == 0
    assert notify.load(path)["outbox"] == []


def test_only_discord_addresses_are_accepted(path):
    assert notify.send(path, "https://evil.example/api/webhooks/1/x", "", post=lambda u, b: pytest.fail("送らない")) == 0
    assert len(notify.load(path)["outbox"]) == 1


def test_long_lists_are_split_under_the_limit(tmp_path):
    p, sent, state = tmp_path / "s.json", [], {}
    notify.queue(state, [], [{"code": str(i), "name": "あ" * 30, "kind": "cut", "reason": "い" * 80} for i in range(60)], [])
    notify.save(p, state)
    assert notify.send(p, HOOK, "https://site.example/", post=lambda u, b: sent.append(b["content"])) == 60
    assert len(sent) > 1 and all(len(c) <= 2000 for c in sent)


def test_write_dataset_keeps_the_state_and_queues_after_two_closes(tmp_path, monkeypatch):
    from datetime import date
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    for i, (lab, day) in enumerate([("検討", "2026-12-18"), ("買い時", "2026-12-21"), ("買い時", "2026-12-22")]):
        config.write_dataset([st(label=lab, day=day, quality=True)], date(2026, 12, 23), sample=False, failed=[], generated_at=str(i))
    s = json.loads(config.NOTIFY_STATE_PATH.read_text())
    assert [i["code"] for i in s["outbox"]] == ["1111"]
    assert [e["kind"] for e in json.loads(config.CHANGES_PATH.read_text())["runs"][0]["events"]] == ["buy"]
