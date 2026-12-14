import threading
import time

import pytest

from pipeline import parallel


@pytest.fixture(autouse=True)
def fresh_throttle(monkeypatch):
    monkeypatch.setattr(parallel, "THROTTLE", parallel.Throttle())
    monkeypatch.setenv("FETCH_DELAY", "0")


def test_workers_and_delay_read_the_environment(monkeypatch):
    monkeypatch.delenv("FETCH_WORKERS", raising=False)
    monkeypatch.delenv("FETCH_DELAY", raising=False)
    assert parallel.workers() == parallel.DEFAULT_WORKERS and parallel.delay() == parallel.DEFAULT_DELAY
    monkeypatch.setenv("FETCH_WORKERS", "2")
    monkeypatch.setenv("FETCH_DELAY", "0.5")
    assert parallel.workers() == 2 and parallel.delay() == 0.5
    monkeypatch.setenv("FETCH_WORKERS", "0")
    assert parallel.workers() == 1                                   # 0以下は、1(順番に)
    monkeypatch.setenv("FETCH_WORKERS", "abc")
    monkeypatch.setenv("FETCH_DELAY", "x")
    assert parallel.workers() == parallel.DEFAULT_WORKERS and parallel.delay() == parallel.DEFAULT_DELAY   # 読めなければ、既定


def test_defaults_are_four_workers_and_four_seconds():
    assert parallel.DEFAULT_WORKERS == 4 and parallel.DEFAULT_DELAY == 4.0


@pytest.mark.parametrize("workers", ["1", "4"])
def test_map_ordered_keeps_order_and_isolates_failures(monkeypatch, workers):
    monkeypatch.setenv("FETCH_WORKERS", workers)

    def f(x):
        time.sleep(0.01 * (5 - x))                                   # 後ろの要素のほうが、先に終わるようにする
        if x == 3:
            raise ValueError("boom")
        return x * 10
    out = parallel.map_ordered(f, [1, 2, 3, 4, 5])
    assert [ok for ok, _ in out] == [True, True, False, True, True]
    assert [v for ok, v in out if ok] == [10, 20, 40, 50]            # 結果は、渡した順
    assert isinstance(out[2][1], ValueError)


def test_map_ordered_runs_in_parallel(monkeypatch):
    monkeypatch.setenv("FETCH_WORKERS", "4")
    seen, lock = set(), threading.Lock()
    gate = threading.Barrier(4, timeout=5)

    def f(x):
        with lock:
            seen.add(threading.get_ident())
        gate.wait()                                                  # 4つが同時に動いていないと、ここで止まる
        return x
    assert [v for _, v in parallel.map_ordered(f, [1, 2, 3, 4])] == [1, 2, 3, 4]
    assert len(seen) == 4


def test_map_ordered_handles_empty_input():
    assert parallel.map_ordered(lambda x: x, []) == []


def test_map_ordered_waits_the_delay_after_each_item(monkeypatch):
    monkeypatch.setenv("FETCH_WORKERS", "1")
    monkeypatch.setenv("FETCH_DELAY", "1.0")
    sleeps = []
    monkeypatch.setattr(parallel.time, "sleep", lambda s: sleeps.append(s))
    parallel.map_ordered(lambda x: x, [1, 2, 3])
    assert sleeps == [1.0, 1.0, 1.0]


def test_map_ordered_scales_the_delay_per_result(monkeypatch):
    """リクエストの少ない処理は、短く待つ。倍率には、成功か・値(失敗なら例外)が渡る"""
    monkeypatch.setenv("FETCH_WORKERS", "1")
    monkeypatch.setenv("FETCH_DELAY", "4.0")
    sleeps = []
    monkeypatch.setattr(parallel.time, "sleep", lambda s: sleeps.append(s))

    def f(x):
        if x == 3:
            raise RuntimeError("boom")
        return x
    seen = []
    def scale(ok, v):
        seen.append((ok, v if ok else str(v)))
        return 0.25 if ok and v == 1 else 1.0
    parallel.map_ordered(f, [1, 2, 3], delay_scale=scale)
    assert sleeps == [1.0, 4.0, 4.0]                                  # 1つ目だけ短い(4.0×0.25)。2つ目(別の値)・失敗は、そのまま
    assert seen == [(True, 1), (True, 2), (False, "boom")]


def test_with_retry_retries_then_gives_up(monkeypatch):
    sleeps = []
    monkeypatch.setattr(parallel.time, "sleep", lambda s: sleeps.append(s))
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("temporary")
        return "ok"
    assert parallel.with_retry(flaky, "X") == "ok" and len(calls) == 3
    assert sleeps == [5, 10]                                         # 5秒、10秒と、待ちを延ばす
    with pytest.raises(RuntimeError, match="X: gave up"):
        parallel.with_retry(lambda: (_ for _ in ()).throw(RuntimeError("always")), "X")


def test_with_retry_raises_fatal_errors_at_once(monkeypatch):
    monkeypatch.setattr(parallel.time, "sleep", lambda s: pytest.fail("待ってはいけない"))
    calls = []

    class Gone(Exception):
        pass

    def f():
        calls.append(1)
        raise Gone("delisted")
    with pytest.raises(Gone):
        parallel.with_retry(f, "X", fatal=(Gone,))
    assert len(calls) == 1                                           # 上場廃止などは、取り直さない


def test_rate_limit_pauses_every_worker(monkeypatch):
    """制限(429)に当たったら、そのワーカーだけでなく、全ワーカーが、次の取得の前に待つ"""
    now = [1000.0]
    monkeypatch.setattr(parallel.time, "monotonic", lambda: now[0])
    slept = []

    def sleep(s):
        slept.append(s)
        now[0] += s
    monkeypatch.setattr(parallel.time, "sleep", sleep)
    n = []

    def limited_once():
        n.append(1)
        if len(n) == 1:
            raise RuntimeError("429 Too Many Requests")
        return "ok"
    assert parallel.with_retry(limited_once, "X") == "ok"
    assert slept[:1] == [5] and sum(slept) >= 60                     # 60秒(1回目)止まってから、取り直す
    t0 = now[0]
    parallel.THROTTLE.hit(30)                                        # 別のワーカーも、同じ待ちに従う
    parallel.THROTTLE.wait()
    assert now[0] - t0 >= 30


def test_is_rate_limited():
    class YFRateLimitError(Exception):
        pass
    assert parallel.is_rate_limited(YFRateLimitError("x"))
    assert parallel.is_rate_limited(RuntimeError("HTTP Error 429: Too Many Requests"))
    assert not parallel.is_rate_limited(RuntimeError("HTTP Error 404: Not Found"))
