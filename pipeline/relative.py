"""業種内の相対評価。全銘柄が揃ってから、同業の中央値と比べて指標とスコアを更新する。

比較対象は「今回取得した銘柄」の中の同業(例: 利回り3.5%以上で絞った後の同業)なので、
業種全体の中央値ではなく、あくまで取得銘柄内の相対位置。同業が少ない業種は対象外にする。
"""
from statistics import median

from .scoring import buy_signal

MIN_PEERS = 4


def _positive(v):
    return v is not None and v > 0


def sector_stats(stocks: list[dict], min_peers: int = MIN_PEERS) -> dict[str, dict[str, float]]:
    """業種ごとの、PER・PBRの中央値(per・pbr)と、その算出に使った銘柄数(per_n・pbr_n)。銘柄数が min_peers に満たない指標は、入れない。"""
    by_sector: dict[str, dict[str, list[float]]] = {}
    for s in stocks:
        sec = s.get("sector")
        if not sec:
            continue
        d = by_sector.setdefault(sec, {"per": [], "pbr": []})
        for k in ("per", "pbr"):
            if _positive(s["metrics"].get(k)):
                d[k].append(s["metrics"][k])
    out: dict[str, dict[str, float]] = {}
    for sec, d in by_sector.items():
        row: dict[str, float] = {}
        for k, v in d.items():
            if len(v) >= min_peers:
                row[k], row[f"{k}_n"] = median(v), len(v)
        out[sec] = row
    return out


def sector_medians(stocks: list[dict], min_peers: int = MIN_PEERS) -> dict[str, dict[str, float]]:
    """業種ごとの中央値(per・pbr)だけ。"""
    return {sec: {k: v for k, v in row.items() if not k.endswith("_n")} for sec, row in sector_stats(stocks, min_peers).items()}


def annotate(stocks: list[dict], min_peers: int = MIN_PEERS) -> None:
    """各銘柄の metrics に per_vs_sector / pbr_vs_sector(同業中央値に対する倍率)を入れ、signalを再計算する。
    比べる基準の中身(同業の中央値 per_sector_median・pbr_sector_median と、その銘柄数 per_sector_n・pbr_sector_n)も入れる(画面で、倍率の根拠を見せるため)。"""
    med = sector_stats(stocks, min_peers)
    for s in stocks:
        m, sm = s["metrics"], med.get(s.get("sector") or "", {})
        for k in ("per", "pbr"):
            m[f"{k}_vs_sector"] = round(m[k] / sm[k], 2) if k in sm and _positive(m.get(k)) else None
            m[f"{k}_sector_median"] = round(sm[k], 2) if k in sm else None
            m[f"{k}_sector_n"] = sm.get(f"{k}_n")
        s["signal"] = buy_signal(m)
