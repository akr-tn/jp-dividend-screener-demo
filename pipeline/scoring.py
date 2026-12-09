"""買い時スコア(0〜100の目安)。8つの観点で採点し、危険信号があれば上限をかける。

観点と配点(満点):
  割安度 30 / 配当の安定性 20 / 財務健全性 10 / 配当のキャッシュ裏付け 10 /
  成長性 10 / 収益性 8 / タイミング 6 / 株価の安定性・流動性 6

- ルール1つ=関数1つ。閾値は各関数の中の定数で調整する。
- 取得できなかった指標のルールは対象外とし、満点の合計で正規化する(欠損で不利にしない)。
  例: 金融業は流動比率やフリーCFが取れないことが多く、その分は採点から外れる。
- 警告(配当性向100%超など)が1つでもあれば、スコアは WARNING_CAP を超えない(=「買い時」にならない)。
- 業種を問わない一律の閾値に加え、同業(取得銘柄内)の中央値との比較も使う(relative.py)。
"""
from typing import Callable, NamedTuple, Optional

LABEL_BUY, LABEL_CONSIDER, LABEL_WAIT = "買い時", "検討", "様子見"
THRESHOLD_BUY, THRESHOLD_CONSIDER = 70, 50
WARNING_CAP = THRESHOLD_BUY - 1

VALUATION, STABILITY, HEALTH, CASHFLOW, GROWTH, QUALITY, TIMING, MARKET = (
    "valuation", "stability", "health", "cashflow", "growth", "quality", "timing", "market")
CATEGORY_LABELS = {
    VALUATION: "割安度", STABILITY: "配当の安定性", HEALTH: "財務健全性", CASHFLOW: "配当のキャッシュ裏付け",
    GROWTH: "成長性", QUALITY: "収益性", TIMING: "タイミング", MARKET: "株価の安定性・流動性",
}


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


# --- 割安度(30) ---
def _yield_percentile(m) -> Optional[Rule]:
    pct = m.get("yield_percentile")
    if pct is None:
        return None
    pts = _tier(pct, [(70, 12), (50, 8), (30, 4)])
    years = m.get("yield_years")
    span = f"過去{years:g}年" if years else "過去"
    return Rule(VALUATION, 12, pts, pct >= 50, f"利回りは{span}の上位{100 - pct}%水準(平均 {m['yield_avg']:.2f}%)")


def _per(m) -> Optional[Rule]:
    per = m.get("per")
    if not per or per <= 0:
        return None
    pts = _tier(per, [(12, 6), (15, 5), (20, 2)], reverse=True)
    return Rule(VALUATION, 6, pts, per <= 15, f"PER {per:.1f}倍(15倍以下で割安目安)")


def _pbr(m) -> Optional[Rule]:
    pbr = m.get("pbr")
    if not pbr or pbr <= 0:
        return None
    pts = _tier(pbr, [(1.0, 6), (1.5, 4), (2.0, 2)], reverse=True)
    return Rule(VALUATION, 6, pts, pbr <= 1.5, f"PBR {pbr:.2f}倍(1.5倍以下で割安目安)")


def _sector_relative(m) -> Optional[Rule]:
    rel = [v for v in (m.get("per_vs_sector"), m.get("pbr_vs_sector")) if v is not None]
    if not rel:
        return None
    avg = sum(rel) / len(rel)
    per, pbr = m.get("per_vs_sector"), m.get("pbr_vs_sector")
    parts = " / ".join(f"{n} {v:.2f}倍" for n, v in (("PER", per), ("PBR", pbr)) if v is not None)
    return Rule(VALUATION, 6, _tier(avg, [(0.8, 6), (1.0, 4), (1.2, 2)], reverse=True), avg <= 1.0,
                f"同業中央値比 {parts}(1倍未満は同業より割安)")


# --- 配当の安定性(20) ---
def _nocut(m) -> Rule:
    ns = m.get("nocut_years", 0)
    return Rule(STABILITY, 7, _tier(ns, [(10, 7), (5, 4), (3, 2)]), ns >= 5, f"非減配 {ns}年")


def _payout(m) -> Optional[Rule]:
    po = m.get("payout")
    if po is None or po <= 0:
        return None
    pts = _tier(po, [(50, 6), (70, 4), (90, 2)], reverse=True)
    return Rule(STABILITY, 6, pts, po <= 70, f"配当性向 {po:.0f}%(70%以下で余力あり)")


def _earnings_stable(m) -> Optional[Rule]:
    st = m.get("earnings_stable")
    if st is None:
        return None
    return Rule(STABILITY, 4, 4 if st else 0, st, "直近の純利益は黒字を維持" if st else "直近の純利益に赤字の年がある")


def _increase(m) -> Rule:
    n = m.get("increase_years", 0)
    return Rule(STABILITY, 3, _tier(n, [(5, 3), (3, 2), (1, 1)]), n >= 3, f"連続増配 {n}年")


# --- 財務健全性(10) ---
def _debt_to_equity(m) -> Optional[Rule]:
    v = m.get("debt_to_equity")
    if v is None or v < 0:
        return None
    return Rule(HEALTH, 5, _tier(v, [(50, 5), (100, 4), (200, 2)], reverse=True), v <= 100, f"有利子負債/自己資本 {v:.0f}%(100%以下が目安)")


def _current_ratio(m) -> Optional[Rule]:
    v = m.get("current_ratio")
    if v is None or v <= 0:
        return None
    return Rule(HEALTH, 5, _tier(v, [(1.5, 5), (1.0, 3), (0.8, 1)]), v >= 1.0, f"流動比率 {v:.2f}(1以上で短期の支払い余力あり)")


# --- 配当のキャッシュ裏付け(10) ---
def _fcf_coverage(m) -> Optional[Rule]:
    v = m.get("fcf_coverage")
    if v is None:
        return None
    pts = 10 if v >= 2 else 7 if v >= 1.2 else 4 if v >= 1 else 0
    return Rule(CASHFLOW, 10, pts, v >= 1, f"フリーCFによる配当カバー {v:.1f}倍(1倍以上で配当を賄えている)")


# --- 成長性(10) ---
def _dividend_cagr(m) -> Optional[Rule]:
    g = m.get("dividend_cagr")
    if g is None:
        return None
    return Rule(GROWTH, 4, _tier(g, [(7, 4), (3, 3), (0, 1)]), g >= 3, f"配当の年平均成長率 {g:+.1f}%")


def _revenue_growth(m) -> Optional[Rule]:
    g = m.get("revenue_growth")
    if g is None:
        return None
    return Rule(GROWTH, 3, _tier(g, [(5, 3), (0, 1)]), g >= 0, f"売上成長 {g:+.1f}%")


def _earnings_growth(m) -> Optional[Rule]:
    g = m.get("earnings_growth")
    if g is None:
        return None
    return Rule(GROWTH, 3, _tier(g, [(10, 3), (0, 2)]), g >= 0, f"利益成長 {g:+.1f}%")


# --- 収益性(8) ---
def _roe(m) -> Optional[Rule]:
    v = m.get("roe")
    if v is None:
        return None
    return Rule(QUALITY, 5, _tier(v, [(10, 5), (8, 3), (5, 1)]), v >= 8, f"ROE {v:.1f}%(8%以上が目安)")


def _op_margin(m) -> Optional[Rule]:
    v = m.get("op_margin")
    if v is None:
        return None
    return Rule(QUALITY, 3, _tier(v, [(10, 3), (5, 1)]), v >= 5, f"営業利益率 {v:.1f}%")


# --- タイミング(6) ---
def _ma200(m) -> Optional[Rule]:
    dev = m.get("ma200_dev")
    if dev is None:
        return None
    return Rule(TIMING, 4, _tier(dev, [(-5, 4), (0, 3), (10, 1)], reverse=True), dev <= 0, f"株価は200日移動平均比 {dev:+.1f}%")


def _pos52(m) -> Optional[Rule]:
    pos = m.get("pos52")
    if pos is None:
        return None
    return Rule(TIMING, 2, _tier(pos, [(30, 2), (60, 1)], reverse=True), pos <= 60, f"52週レンジの下から {pos:.0f}%の位置")


# --- 株価の安定性・流動性(6) ---
def _volatility(m) -> Optional[Rule]:
    v = m.get("volatility")
    if v is None:
        return None
    return Rule(MARKET, 3, _tier(v, [(20, 3), (30, 2), (40, 1)], reverse=True), v <= 30, f"株価の年率変動 {v:.0f}%(30%以下で安定)")


def _liquidity(m) -> Optional[Rule]:
    t = m.get("avg_turnover")
    if t is None:
        return None
    pts = 3 if t >= 1e8 else 2 if t >= 3e7 else 1 if t >= 1e7 else 0
    return Rule(MARKET, 3, pts, t >= 3e7, f"1日平均売買代金 {t / 1e8:.2f}億円(3,000万円以上で売買しやすい)")


RULES: list[Callable[[dict], Optional[Rule]]] = [
    _yield_percentile, _per, _pbr, _sector_relative,
    _nocut, _payout, _earnings_stable, _increase,
    _debt_to_equity, _current_ratio,
    _fcf_coverage,
    _dividend_cagr, _revenue_growth, _earnings_growth,
    _roe, _op_margin,
    _ma200, _pos52,
    _volatility, _liquidity,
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
    t = m.get("avg_turnover")
    if t is not None and t < 1e7:
        w.append(f"1日平均売買代金が{t / 1e4:.0f}万円と小さく、売買しにくい可能性があります")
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
