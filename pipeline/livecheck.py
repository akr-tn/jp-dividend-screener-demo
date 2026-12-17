"""ライブ検証: 判定が、実際に、その後の値動きとどう結びついたかを、時間をかけて測る。

過去のデータで試すバックテストには、限界がある(上場廃止になった銘柄が入っていない・取れる決算が短い・当時は見えなかった情報が混ざる)。
そこで、実際の更新のたびに(週に1回)、全銘柄の判定と株価を記録(live_log.json)し、30日・90日・180日たったあとの値動きを、判定ごとに集計する(live_check.json)。
値動きは「株価の変化」だけ(配当は入れない)。観察の期間が短いうちは、件数が少なく、偶然の差かどうかは、言えない。
"""
from datetime import date

KEEP_SNAPSHOTS = 120
MIN_GAP_DAYS = 6            # 週に1回ほど記録する(更新は1日に2回あるので、間引く)
HORIZONS = (30, 90, 180)
TIERS = ("q", "b", "c", "w", "x")      # 厳選 / 候補 / 注目 / 様子見 / 見送り
TIER_NAME = {"q": "厳選", "b": "候補", "c": "注目", "w": "様子見", "x": "見送り"}
MAX_ABS_RETURN = 300.0      # 分割などで、株価の基準がずれた疑いのある値(±300%超)は、集計から外す


def tier_of(s: dict) -> str:
    label = (s.get("signal") or {}).get("label")
    if label == "買い時":
        return "q" if s.get("quality") else "b"
    return {"検討": "c", "様子見": "w"}.get(label, "x")


def snapshot(today: str, stocks: list[dict]) -> dict:
    return {"d": today, "s": {s["code"]: [tier_of(s), (s.get("metrics") or {}).get("price")] for s in stocks
                              if (s.get("metrics") or {}).get("price")}}


def update_log(log: dict | None, today: str, stocks: list[dict]) -> dict:
    snaps = list((log or {}).get("snapshots") or [])
    if snaps and (date.fromisoformat(today) - date.fromisoformat(snaps[-1]["d"])).days < MIN_GAP_DAYS:
        return {"snapshots": snaps}
    snaps.append(snapshot(today, stocks))
    return {"snapshots": snaps[-KEEP_SNAPSHOTS:]}


def _stats(rets: list[float]) -> dict:
    rs = sorted(rets)
    n = len(rs)
    return {"n": n, "mean": round(sum(rs) / n, 2), "median": round(rs[n // 2] if n % 2 else (rs[n // 2 - 1] + rs[n // 2]) / 2, 2),
            "pos": round(sum(1 for r in rs if r > 0) / n * 100, 1)} if n else {"n": 0}


def evaluate(log: dict | None, stocks: list[dict], today: str) -> dict:
    """各期間(30・90・180日)について、その日数より前の記録のうち、最も新しいものを選び、いまの株価との変化を、判定ごとに集計する"""
    now = date.fromisoformat(today)
    cur = {s["code"]: (s.get("metrics") or {}).get("price") for s in stocks}
    snaps = (log or {}).get("snapshots") or []
    out = []
    for h in HORIZONS:
        old = [sn for sn in snaps if (now - date.fromisoformat(sn["d"])).days >= h]
        if not old:
            out.append({"days": h, "snapshot": None})
            continue
        sn = old[-1]
        by: dict[str, list[float]] = {t: [] for t in TIERS}
        for code, (tier, p0) in sn["s"].items():
            p1 = cur.get(code)
            if not p0 or not p1:
                continue
            r = (p1 / p0 - 1) * 100
            if abs(r) <= MAX_ABS_RETURN:
                by[tier].append(r)
        allr = [r for rs in by.values() for r in rs]
        out.append({"days": h, "snapshot": sn["d"], "all": _stats(allr),
                    "groups": {TIER_NAME[t]: _stats(by[t]) for t in TIERS},
                    # 候補以上(厳選・候補)と、それ以外の差(平均の、ポイント差)
                    "buy_gap": round(_stats(by["q"] + by["b"]).get("mean", 0) - _stats(by["c"] + by["w"] + by["x"]).get("mean", 0), 2)
                    if by["q"] + by["b"] and by["c"] + by["w"] + by["x"] else None})
    return {"as_of": today, "snapshots": len(snaps), "first": snaps[0]["d"] if snaps else None, "horizons": out}
