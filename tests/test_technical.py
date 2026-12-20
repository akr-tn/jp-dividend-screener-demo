"""テクニカル指標(移動平均線からの乖離・MACD・トレンドの並び)。"""
import random

import pytest

from pipeline import technical as T


def ref_ema(v, n):
    """素直な再計算(出発点は最初のn個の単純平均)。"""
    k = 2 / (n + 1)
    e = sum(v[:n]) / n
    out = [None] * (n - 1) + [e]
    for x in v[n:]:
        e += (x - e) * k
        out.append(e)
    return out


def walk(n=600, seed=1):
    random.seed(seed)
    c = [1000.0]
    for _ in range(n):
        c.append(max(50.0, c[-1] * (1 + random.gauss(0.0003, 0.012))))
    return c


def prices_of(closes):
    return [(f"d{i:05d}", v) for i, v in enumerate(closes)]


def test_sma_series_matches_the_plain_average():
    c = walk(300)
    s = T.sma_series(c, 25)
    assert s[:24] == [None] * 24 and s[24] == pytest.approx(sum(c[:25]) / 25) and s[-1] == pytest.approx(sum(c[-25:]) / 25)


def test_macd_matches_a_plain_recalculation():
    c = walk(400)
    macd, sig, hist = T.macd_series(c)
    f, s = ref_ema(c, 12), ref_ema(c, 26)
    m = [a - b for a, b in zip(f[25:], s[25:])]
    sg = ref_ema(m, 9)
    assert macd[-1] == pytest.approx(m[-1]) and sig[-1] == pytest.approx(sg[-1]) and hist[-1] == pytest.approx(m[-1] - sg[-1])
    assert macd[24] is None and sig[25] is None and hist[32] is None and hist[33] is not None   # 26日目からMACD、34日目からシグナル・ヒストグラム


def test_macd_needs_enough_history():
    assert T.macd_series(walk(30)[:30]) is None
    assert T.build_technical(prices_of(walk(30)[:30]), []) == (None, {})


def test_cross_state_detects_a_recent_sign_change():
    assert T.cross_state([-1.0, -0.5, -0.2, 0.1, 0.4, 0.6]) == 1
    assert T.cross_state([1.0, 0.5, 0.2, -0.1, -0.4, -0.6]) == -1
    assert T.cross_state([-1.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6]) == 0     # 6日前の交差は、「直後」ではない
    assert T.cross_state([0.2, 0.3, 0.4]) == 0 and T.cross_state([None, None]) == 0


def test_trend_of_the_three_lines():
    assert T.trend_of(120, {25: 110, 75: 100, 200: 90})[0] == "up"
    assert T.trend_of(80, {25: 90, 75: 100, 200: 110})[0] == "down"
    assert T.trend_of(105, {25: 110, 75: 100, 200: 90})[0] == "mixed"
    assert T.trend_of(120, {25: 110, 75: 100, 200: None})[0] == "up"      # 200日線が無いときは、25・75日線で見る
    assert T.trend_of(120, {25: None, 75: 100, 200: 90}) == (None, None)


def test_build_technical_aligns_the_chart_series_with_the_weekly_points():
    c = walk(700)
    pr = prices_of(c)
    dates = [p[0] for p in pr][::5] + [pr[-1][0]]
    t, flat = T.build_technical(pr, dates)
    assert len(t["ma"]["d200"]) == len(dates) and t["ma"]["d200"][0] is None       # 最初の週は、200日に満たない
    assert t["ma"]["d25"][-1] == pytest.approx(sum(c[-25:]) / 25, abs=0.6)   # 1000円以上は、整数に丸める
    assert t["macd"]["n"] == T.MACD_POINTS == len(t["macd"]["hist"]) == len(t["macd"]["macd"]) == len(t["macd"]["signal"])
    now = t["now"]
    assert now["dev25"] == pytest.approx((c[-1] / (sum(c[-25:]) / 25) - 1) * 100, abs=0.01)
    assert now["lines"] == 3 and 0 <= now["above"] <= 3 and now["cross"] in (-1, 0, 1)
    assert flat["ma25_dev"] == now["dev25"] and flat["ma75_dev"] == now["dev75"]
    assert flat["macd_pct"] == pytest.approx(now["macd"] / c[-1] * 100, abs=0.01)


def test_build_technical_with_less_than_200_days_keeps_the_short_lines():
    c = walk(120)
    pr = prices_of(c)
    t, flat = T.build_technical(pr, [p[0] for p in pr][::5])
    assert t["now"]["ma200"] is None and t["now"]["dev200"] is None and t["now"]["lines"] == 2
    assert t["now"]["ma75"] is not None and flat["ma75_dev"] is not None
