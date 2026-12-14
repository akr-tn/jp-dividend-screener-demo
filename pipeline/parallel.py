"""取得の並列化と、再試行、Yahooの制限(429: Too Many Requests)に当たったときの待ち。

株・ETF・J-REITの取得は、1銘柄ずつ順番に取ると、待ち時間だけで30分近くかかる。そこで、少しだけ並列にする(既定は2並列)。
Yahooの制限に当たったら、全ワーカーが、そろって、しばらく待つ(THROTTLE)。
環境変数: FETCH_WORKERS(並列数。1なら、従来どおり順番に)・FETCH_DELAY(1銘柄ごとの待ち。秒)。
"""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

DEFAULT_WORKERS = 2     # 4本・3本では、Yahooの制限(429)に当たった(毎秒10回前後)。順番に取っていたとき(毎秒2.5回前後)は、当たらなかった
DEFAULT_DELAY = 2.0      # 1銘柄を取り終えたあとの待ち(秒)。ワーカーごと
PROGRESS_EVERY = 100     # 何銘柄ごとに、経過をログに出すか


def workers() -> int:
    try:
        return max(1, int(os.environ.get("FETCH_WORKERS") or DEFAULT_WORKERS))
    except ValueError:
        return DEFAULT_WORKERS


def delay() -> float:
    try:
        return max(0.0, float(os.environ.get("FETCH_DELAY") or DEFAULT_DELAY))
    except ValueError:
        return DEFAULT_DELAY


class Throttle:
    """制限(429)に当たったとき、全ワーカーを、指定の秒数だけ止める。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._until = 0.0

    def hit(self, seconds: float) -> None:
        with self._lock:
            self._until = max(self._until, time.monotonic() + seconds)

    def wait(self) -> None:
        while True:
            with self._lock:
                rest = self._until - time.monotonic()
            if rest <= 0:
                return
            time.sleep(min(rest, 5))


THROTTLE = Throttle()


def is_rate_limited(e: Exception) -> bool:
    return type(e).__name__ == "YFRateLimitError" or "Too Many Requests" in str(e) or "429" in str(e)


def with_retry(fn, label: str, tries: int = 3, fatal: tuple = ()):
    """fn() を、失敗したら、最大 tries 回まで取り直す。fatal の例外(上場廃止など、取り直しても同じもの)は、すぐ投げる。
    制限(429)のときは、全ワーカーを60秒×回数だけ止める。それ以外は、5秒×回数だけ待つ。"""
    for n in range(tries):
        THROTTLE.wait()
        try:
            return fn()
        except fatal:
            raise
        except Exception as e:
            limited = is_rate_limited(e)
            print(f"  retry {label} ({n + 1}/{tries}){' [rate limited]' if limited else ''}: {e}")
            if limited:
                THROTTLE.hit(60 * (n + 1))
            else:
                time.sleep(5 * (n + 1))
    raise RuntimeError(f"{label}: gave up")


def map_ordered(func, items, what: str = "stocks"):
    """items の各要素に func を当てる(並列)。結果は、items と同じ順の [(True, 値) または (False, 例外)]。
    1つが失敗しても、他は続ける。1銘柄ごとに、delay() 秒待つ(Yahooへの負荷を抑える)。経過は、PROGRESS_EVERY 件ごとにログに出す。"""
    items = list(items)
    total, done, lock, t0 = len(items), [0], threading.Lock(), time.monotonic()

    def one(item):
        THROTTLE.wait()
        try:
            res = (True, func(item))
        except Exception as e:
            res = (False, e)
        time.sleep(delay())
        with lock:
            done[0] += 1
            if done[0] % PROGRESS_EVERY == 0 or done[0] == total:
                print(f"  progress {done[0]}/{total} {what} ({(time.monotonic() - t0) / 60:.1f} min)")
        return res

    n = min(workers(), max(1, total))
    if n == 1:
        return [one(it) for it in items]
    with ThreadPoolExecutor(max_workers=n) as ex:
        return list(ex.map(one, items))
