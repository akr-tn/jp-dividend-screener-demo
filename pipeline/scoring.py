"""買い時スコア(0〜100の目安)。5つの観点で採点し、危険信号があれば上限をかける。

観点と配点(満点):
  割安度 35 / 配当の安定性 30 / 成長性 15 / 収益性 10 / タイミング 10

- ルール1つ=関数1つ。閾値は各関数の中の定数で調整する。
- 取得できなかった指標のルールは対象外とし、満点の合計で正規化する(欠損で不利にしない)。
- 警告(配当性向100%超など)が1つでもあれば、スコアは WARNING_CAP を超えない(=「買い時」にならない)。
- PER/PBRは業種を問わない一律の閾値。銀行・保険などPBRが低い業種では割安に出やすい点に注意。
"""
from typing import Callable, NamedTuple, Optional

LABEL_BUY, LABEL_CONSIDER, LABEL_WAIT = "買い時", "検討", "様子見"
THRESHOLD_BUY, THRESHOLD_CONSIDER = 70, 50
WARNING_CAP = THRESHOLD_BUY - 1

VALUATION, STABILITY, GROWTH, QUALITY, TIMING = "valuation", "stability", "growth", "quality", "timing"
CATEGORY_LABELS = {VALUATION: "割安度", STABILITY: "配当の安定性", GROWTH: "成長性", QUALITY: "収益性", TIMING: "タイミング"}


class Rule(NamedTuple):
    category: str
    max_pts: int
    pts: int
    ok: bool
    text: str


def _tier(value, tiers, default=0, reverse=False):
    """tiers=[(閾値, 点)] を先頭から評価。reverse=False: value>=閾値、True: value<=閾値。"""
    for th, pts in tiers:
        if (value <= th) if reverse else (value >= th):
            return pts
    return default


# --- 割安度(35) ---
def _yield_percentile(m) -> Optional[Rule]:
    pct = m.get("yield_percentile")
    if pct is None:
        return None
    pts = _tier(pct, [(70, 15), (50, 10), (30, 5)])
    return Rule(VALUATION, 15, pts, pct >= 50, f"利回りは過去5年の上位{100 - pct}%水準(平均 {m['yield_avg5']:.2f}%)")


def _per(m) -> Optional[Rule]:
    per = m.get("per")
    if not per or per <= 0:
        return None
    pts = _tier(per, [(12, 10), (15, 8), (20, 4)], reverse=True)
    return Rule(VALUATION, 10, pts, per <= 15, f"PER {per:.1f}倍(15倍以下で割安目安)")


def _pbr(m) -> Optional[Rule]:
    pbr = m.get("pbr")
    if not pbr or pbr <= 0:
        return None
    pts = _tier(pbr, [(1.0, 10), (1.5, 7), (2.0, 3)], reverse=True)
    return Rule(VALUATION, 10, pts, pbr <= 1.5, f"PBR {pbr:.2f}倍(1.5倍以下で割安目安)")


# --- 配当の安定性(30) ---
def _nocut(m) -> Rule:
    ns = m.get("nocut_years", 0)
    return Rule(STABILITY, 10, _tier(ns, [(10, 10), (5, 6), (3, 3)]), ns >= 5, f"非減配 {ns}年")


def _payout(m) -> Optional[Rule]:
    po = m.get("payout")
    if po is None or po <= 0:
        return None
    pts = _tier(po, [(50, 10), (70, 7), (90, 3)], reverse=True)
    return Rule(STABILITY, 10, pts, po <= 70, f"配当性向 {po:.0f}%(70%以下で余力あり)")


def _earnings_stable(m) -> Optional[Rule]:
    st = m.get("earnings_stable")
    if st is None:
        return None
    return Rule(STABILITY, 5, 5 if st else 0, st, "直近の純利益は黒字を維持" if st else "直近の純利益に赤字の年がある")


def _increase(m) -> Rule:
    n = m.get("increase_years", 0)
    return Rule(STABILITY, 5, _tier(n, [(5, 5), (3, 3), (1, 1)]), n >= 3, f"連続増配 {n}年")


# --- 成長性(15) ---
def _dividend_cagr(m) -> Optional[Rule]:
    g = m.get("dividend_cagr")
    if g is None:
        return None
    return Rule(GROWTH, 6, _tier(g, [(7, 6), (3, 4), (0, 2)]), g >= 3, f"配当の年平均成長率 {g:+.1f}%")


def _revenue_growth(m) -> Optional[Rule]:
    g = m.get("revenue_growth")
    if g is None:
        return None
    return Rule(GROWTH, 4, _tier(g, [(5, 4), (0, 2)]), g >= 0, f"売上成長 {g:+.1f}%")


def _earnings_growth(m) -> Optional[Rule]:
    g = m.get("earnings_growth")
    if g is None:
        return None
    return Rule(GROWTH, 5, _tier(g, [(10, 5), (0, 3)]), g >= 0, f"利益成長 {g:+.1f}%")


# --- 収益性(10) ---
def _roe(m) -> Optional[Rule]:
    v = m.get("roe")
    if v is None:
        return None
    return Rule(QUALITY, 6, _tier(v, [(10, 6), (8, 4), (5, 2)]), v >= 8, f"ROE {v:.1f}%(8%以上が目安)")


def _op_margin(m) -> Optional[Rule]:
    v = m.get("op_margin")
    if v is None:
        return None
    return Rule(QUALITY, 4, _tier(v, [(10, 4), (5, 2)]), v >= 5, f"営業利益率 {v:.1f}%")


# --- タイミング(10) ---
def _ma200(m) -> Optional[Rule]:
    dev = m.get("ma200_dev")
    if dev is None:
        return None
    return Rule(TIMING, 6, _tier(dev, [(-5, 6), (0, 4), (10, 2)], reverse=True), dev <= 0, f"株価は200日移動平均比 {dev:+.1f}%")


def _pos52(m) -> Optional[Rule]:
    pos = m.get("pos52")
    if pos is None:
        return None
    return Rule(TIMING, 4, _tier(pos, [(30, 4), (60, 2)], reverse=True), pos <= 60, f"52週レンジの下から {pos:.0f}%の位置")


RULES: list[Callable[[dict], Optional[Rule]]] = [
    _yield_percentile, _per, _pbr,
    _nocut, _payout, _earnings_stable, _increase,
    _dividend_cagr, _revenue_growth, _earnings_growth,
    _roe, _op_margin,
    _ma200, _pos52,
]


def warnings_for(m: dict) -> list[str]:
    """買い時と判定してはいけない危険信号。"""
    w = []
    po = m.get("payout")
    if po is not None and po > 100:
        w.append(f"配当性向が{po:.0f}%と100%超: 配当が利益で賄えていません")
    y = m.get("yield")
    if y is not None and y > 8:
        w.append(f"利回りが{y:.1f}%と高水準: 減配リスクや一時的な要因の可能性があります")
    if m.get("latest_loss"):
        w.append("直近の純利益が赤字です")
    if m.get("nocut_years", 0) < 3 and m.get("annual_years", 0) >= 4:
        w.append("直近3年以内に減配があります")
    return w


def label_for(score: int) -> str:
    return LABEL_BUY if score >= THRESHOLD_BUY else LABEL_CONSIDER if score >= THRESHOLD_CONSIDER else LABEL_WAIT


def buy_signal(m: dict) -> dict:
    """{score, label, reasons, categories, warnings}。投資助言ではなく目安。"""
    rules = [r for r in (rule(m) for rule in RULES) if r]
    total = sum(r.max_pts for r in rules)
    raw = round(sum(r.pts for r in rules) / total * 100) if total else 0
    warnings = warnings_for(m)
    score = min(raw, WARNING_CAP) if warnings else raw
    categories = []
    for key, label in CATEGORY_LABELS.items():
        rs = [r for r in rules if r.category == key]
        if rs:
            categories.append({"key": key, "label": label, "score": sum(r.pts for r in rs), "max": sum(r.max_pts for r in rs)})
    return {
        "score": score, "label": label_for(score), "raw_score": raw,
        "reasons": [{"ok": r.ok, "text": r.text, "category": r.category} for r in rules],
        "categories": categories, "warnings": warnings,
    }
