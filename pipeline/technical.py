"""テクニカル指標(移動平均線からの乖離・MACD・トレンドの並び)。詳細ページの参考表示と、ライブ検証の記録に使う。

買い時の点数・判定には使わない(このアプリの目的は、長期で持てる優良高配当銘柄を選ぶことで、
売買の時期を見る短期の指標は、まだ、効くかを確かめていないため)。記録だけ残して、あとで検証できるようにする。

入力は、日足の終値 [(日付, 終値), ...](古い順)。配当落ち・株式分割の調整はしていない終値(生データのまま)。
"""
from __future__ import annotations

MA_DAYS = (25, 75, 200)
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9
MACD_POINTS = 104        # MACDのグラフに出す点の数(週足で約2年。株価のグラフの、右の端に揃える)
CROSS_DAYS = 5           # 「クロス直後」と呼ぶ日数(直近の5営業日以内)


def sma_series(closes: list[float], n: int) -> list[float | None]:
    """n日の単純移動平均の系列(n日に満たない日は None)。累積和で、1回の走査で出す。"""
    out: list[float | None] = [None] * len(closes)
    total = 0.0
    for i, c in enumerate(closes):
        total += c
        if i >= n:
            total -= closes[i - n]
        if i >= n - 1:
            out[i] = total / n
    return out


def ema_series(values: list[float], n: int) -> list[float]:
    """n日の指数移動平均。最初のn個の単純平均を出発点にする(n日目より前は、その出発点と同じ値で埋める)。"""
    if not values:
        return []
    k = 2 / (n + 1)
    e = sum(values[:n]) / min(n, len(values))
    out = []
    for i, v in enumerate(values):
        if i >= n:
            e += (v - e) * k
        out.append(e)
    return out


def macd_series(closes: list[float]):
    """(macd, signal, hist) の系列。MACD=EMA12-EMA26、シグナル=MACDのEMA9、ヒストグラム=MACD-シグナル。
    26日に満たない日は、MACDを出さない(None)。"""
    if len(closes) < MACD_SLOW + MACD_SIGNAL:
        return None
    fast, slow = ema_series(closes, MACD_FAST), ema_series(closes, MACD_SLOW)
    macd = [f - s for f, s in zip(fast, slow)]
    start = MACD_SLOW - 1                      # EMA26 が出そろう日から
    sig_tail = ema_series(macd[start:], MACD_SIGNAL)
    signal: list[float | None] = [None] * start + sig_tail
    sig_start = start + MACD_SIGNAL - 1        # シグナルが出そろう日から
    m: list[float | None] = [None] * start + macd[start:]
    hist: list[float | None] = [None] * len(closes)
    for i in range(sig_start, len(closes)):
        hist[i] = macd[i] - signal[i]
    for i in range(start, sig_start):          # シグナルが出そろう前は、MACDだけ(クロスは判定しない)
        signal[i] = None
    return m, signal, hist


def _r(v, nd=2):
    """丸める。nd=0 のときは整数(JSONで「1255.0」と出さず、ファイルを軽くする)。"""
    if v is None:
        return None
    return int(round(v)) if nd == 0 else round(v, nd)


def digits_for(px: float | None) -> tuple[int, int]:
    """(線の値の小数桁, MACDの小数桁)。値が大きいほど、桁を減らして、グラフ用の系列を軽くする。"""
    if px is None:
        return 2, 3
    return (0, 1) if px >= 1000 else (1, 2) if px >= 100 else (2, 3)


def rsi(prices, n: int = 14):
    """RSI(単純平均版)。30以下は売られすぎ、70以上は買われすぎの目安。prices は [(日付, 終値)]。"""
    closes = [p[1] for p in prices[-(n + 1):]]
    if len(closes) < n + 1:
        return None
    diffs = [b - a for a, b in zip(closes, closes[1:])]
    up, down = sum(d for d in diffs if d > 0) / n, -sum(d for d in diffs if d < 0) / n
    return 100.0 if down == 0 else round(100 - 100 / (1 + up / down), 1)


def cross_state(hist: list[float | None], days: int = CROSS_DAYS):
    """直近 days 日以内に、ヒストグラムの符号が変わったか。1=ゴールデンクロス(下→上)、-1=デッドクロス、0=なし。"""
    tail = [h for h in hist[-(days + 1):] if h is not None]
    if len(tail) < 2:
        return 0
    if tail[0] <= 0 < tail[-1]:
        return 1
    if tail[0] >= 0 > tail[-1]:
        return -1
    return 0


def trend_of(px, mas: dict):
    """株価と25・75・200日線の並び。(コード, ひとこと)。"""
    m25, m75, m200 = mas.get(25), mas.get(75), mas.get(200)
    if px is None or m25 is None or m75 is None:
        return None, None
    chain_up = px > m25 > m75 and (m200 is None or m75 > m200)
    chain_dn = px < m25 < m75 and (m200 is None or m75 < m200)
    if chain_up:
        return "up", "上昇傾向(株価が上、短期・中期・長期の線が、上から順に並んでいます)"
    if chain_dn:
        return "down", "下降傾向(株価が下、短期・中期・長期の線が、下から順に並んでいます)"
    return "mixed", "もみあい・転換中(株価と線の並びが、入り組んでいます)"


def build_technical(prices, price_dates: list[str], px: float | None = None):
    """prices: 日足の終値 [(日付, 終値)](古い順)。price_dates: 株価のグラフ(週足)の日付。
    戻り値: 詳細の `technical`(あとで画面に出す値と、グラフの系列)と、一覧・ライブ検証用の数値 `flat`。
    終値が200日に満たないときは、足りない線だけ None。35日に満たないときは、(None, {})。"""
    closes = [p[1] for p in prices]
    if len(closes) < MACD_SLOW + MACD_SIGNAL:
        return None, {}
    px = px if px is not None else closes[-1]
    sm = {n: sma_series(closes, n) for n in MA_DAYS}
    now_ma = {n: sm[n][-1] for n in MA_DAYS}
    dev = {n: (round((px / now_ma[n] - 1) * 100, 2) if now_ma[n] else None) for n in MA_DAYS}

    macd, sig, hist = macd_series(closes)
    cross = cross_state(hist)
    state = ("ゴールデンクロス直後(直近5日以内に、MACDがシグナルを下から上へ抜けた)" if cross == 1
             else "デッドクロス直後(直近5日以内に、MACDがシグナルを上から下へ抜けた)" if cross == -1
             else "MACDがシグナルの上(上向き)" if (hist[-1] or 0) > 0 else "MACDがシグナルの下(下向き)")
    code, note = trend_of(px, now_ma)

    # グラフの系列: 株価のグラフ(週足)の日付に合わせて、その日の値を取り出す
    idx = {p[0]: i for i, p in enumerate(prices)}
    pts = [idx.get(d) for d in price_dates]
    nd, nm = digits_for(px)
    ma_chart = {f"d{n}": [None if i is None else _r(sm[n][i], nd) for i in pts] for n in MA_DAYS}
    tail = pts[-MACD_POINTS:]
    macd_chart = {
        "n": len(tail),
        "macd": [None if i is None else _r(macd[i], nm) for i in tail],
        "signal": [None if i is None else _r(sig[i], nm) for i in tail],
        "hist": [None if i is None else _r(hist[i], nm) for i in tail],
    }
    last = len(closes) - 1
    now = {
        "px": _r(px, nd),
        **{f"ma{n}": _r(now_ma[n], nd) for n in MA_DAYS},
        **{f"dev{n}": dev[n] for n in MA_DAYS},
        "macd": _r(macd[last], 3), "signal": _r(sig[last], 3), "hist": _r(hist[last], 3), "rsi14": rsi(prices),
        "cross": cross, "state": state, "trend": code, "trend_note": note,
        "above": sum(1 for n in MA_DAYS if now_ma[n] is not None and px > now_ma[n]),
        "lines": sum(1 for n in MA_DAYS if now_ma[n] is not None),
    }
    # 一覧・ライブ検証用の数値。MACDは、株価で割った(%)にして、銘柄どうしを比べられるようにする
    flat = {
        "ma25_dev": dev[25], "ma75_dev": dev[75],
        "macd_pct": _r(macd[last] / px * 100, 3) if px else None,
        "macd_hist_pct": _r(hist[last] / px * 100, 3) if px and hist[last] is not None else None,
        "macd_cross": cross,
    }
    return {"now": now, "ma": ma_chart, "macd": macd_chart}, flat
