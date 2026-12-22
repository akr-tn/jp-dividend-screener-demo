"""業種内の相対評価。全銘柄が揃ってから、同じ業種の基準と比べて指標とスコアを更新する。

基準は2通り。
- 東証が公表する、同じ市場・同じ業種の「平均」のPER・PBR(`jpx_sector.py`。会社数 MIN_COS 以上のとき)。業種全体の水準なので、第一の基準
- 取れない・会社数が少ないときは、「今回取得した銘柄」の中の同業の中央値(同業 MIN_PEERS 銘柄以上のとき)。高配当株どうしの比較になり、基準は低め
どちらも無ければ、その銘柄は、同業比の対象外にする。
"""
from statistics import median

from .jpx_sector import lookup
from .scoring import buy_signal

MIN_PEERS = 4        # 取得銘柄の中央値を基準にするときの、同業の銘柄数の下限
MIN_COS = 5          # 東証の業種平均を基準にするときの、会社数の下限(会社数が少ない業種は、平均が、たまたまの値になる)
SRC_JPX, SRC_PEERS = "東証", "同業"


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


def _pick(baseline, market, sector, peers, k):
    """指標 k(per・pbr)の基準を、(値, 会社数, 出どころ)で返す。東証の業種別の平均を優先し、使えないときは、取得銘柄どうしの中央値。どちらも無ければ (None, None, None)。"""
    row = lookup(baseline, market, sector)
    if row and row.get(k) and row["n"] >= MIN_COS:
        return row[k], row["n"], SRC_JPX
    if k in peers:
        return peers[k], peers.get(f"{k}_n"), SRC_PEERS
    return None, None, None


def annotate(stocks: list[dict], baseline: dict | None = None, min_peers: int = MIN_PEERS) -> None:
    """各銘柄の metrics に per_vs_sector / pbr_vs_sector(基準に対する倍率)を入れ、signalを再計算する。
    基準は、東証が公表する「同じ市場・同じ業種の平均」(baseline。会社数 MIN_COS 以上)を優先し、無いときは、取得銘柄の中の同業の中央値。
    比べる基準の中身(値 per_sector_base・pbr_sector_base、会社数 per_sector_n・pbr_sector_n、出どころ per_sector_src・pbr_sector_src、
    東証の月 sector_base_month)も入れる(画面で、倍率の根拠を見せるため)。"""
    med = sector_stats(stocks, min_peers)
    for s in stocks:
        m, peers = s["metrics"], med.get(s.get("sector") or "", {})
        used_jpx = False
        for k in ("per", "pbr"):
            base, n, src = _pick(baseline, s.get("market"), s.get("sector"), peers, k)
            m[f"{k}_vs_sector"] = round(m[k] / base, 2) if base and _positive(m.get(k)) else None
            m[f"{k}_sector_base"] = round(base, 2) if base else None
            m[f"{k}_sector_n"], m[f"{k}_sector_src"] = n, src
            used_jpx = used_jpx or src == SRC_JPX
        m["sector_base_month"] = baseline.get("month") if used_jpx and baseline else None
        s["signal"] = buy_signal(m, (s.get("cut_risk") or {}).get("level"))   # 減配リスク「高」は、買い時にしない(つけ直しても、同じにする)
