"""買い時スコア(0〜100の目安)。8つの観点で採点し、危険信号があれば上限をかける。

観点と配点(満点):
  割安度 45 / 配当の安定性 13 / 財務健全性 8 / 配当のキャッシュ裏付け 8 /
  成長性 8 / 収益性 6 / タイミング 8 / 株価の安定性・流動性 4

割安度は「利回りの水準」と「その銘柄自身の過去と比べて安いか」を見る:
  利回りの水準(3〜5%を最も高く評価。6%以上は加点しない) /
  利回りの位置(3年・5年・10年) / PER・PBRの自己履歴比 / 株価位置(10年レンジ・高値からの下落率)
  に加えて、一律基準(PER・PBR)と同業比も補助的に見る。

配点の根拠(過去10年のバックテスト。株価と配当だけで検証できた範囲。生存者バイアスあり):
  - 利回り3〜5%の銘柄は、全体より、1年で+1.8%、3年で+4.9%だった。6%以上は、悪かった。
  - 利回りの過去比(パーセンタイル)は、その後のリターンと、ほぼ無関係だった(IC +0.001)。
  - 非減配年数・連続増配年数は、平均リターンを上げず、下振れを小さくする働きだった。
  このため、利回りの水準を厚く、利回りの過去比と、非減配・連続増配の配点を薄くした。

- ルール1つ=関数1つ。閾値は各関数の中の定数で調整する。
- 取得できなかった指標のルールは対象外とし、満点の合計で正規化する(欠損で不利にしない)。
- 警告(配当性向100%超など)が1つでもあれば、スコアは WARNING_CAP を超えない(=「買い時」にならない)。
- 「買い時」には、過去比較の物差し(利回り・PER・PBR・株価位置)のうち2つ以上が割安を示すことが必要
  (valuation_gate)。1つしか割安を示さない銘柄は「検討」止まり。買い時を絞るための条件。
- 時価総額が BUY_MIN_MARKET_CAP(300億円)未満の銘柄も、「買い時」にしない(size_limit)。小型の低流動株が、
  高利回りだけで買い時に偏るのを避けるため。時価総額が取れない銘柄は、この条件の対象外(除かない)。
"""
from typing import Callable, NamedTuple, Optional

LABEL_BUY, LABEL_CONSIDER, LABEL_WAIT = "買い時", "検討", "様子見"
THRESHOLD_BUY, THRESHOLD_CONSIDER = 70, 50
WARNING_CAP = THRESHOLD_BUY - 1
BUY_MIN_MARKET_CAP = 300e8   # 買い時にする時価総額の下限(円)=300億円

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


# --- 割安度(45) ---
# 過去比較の物差しで「割安」と数える基準(valuation_gate でも使う)
FAV_YIELD_POS = 70      # 利回りが、過去の上位30%に入る
FAV_VS_SELF = 0.85      # PER・PBRが、自身の過去中央値の85%以下
FAV_PRICE_POS = 30      # 株価が、10年レンジの下位30%


def _yield_blend(m) -> Optional[float]:
    """3年・5年・10年の利回りパーセンタイルの平均(取れた期間だけ)。"""
    vals = [v for v in (m.get("yield_pct_3y"), m.get("yield_pct_5y"), m.get("yield_percentile")) if v is not None]
    return sum(vals) / len(vals) if vals else None


# 利回りの水準(バックテストで、3〜5%が最も良かった。6%以上は加点しない)
YIELD_LEVEL_TIERS = [(3.0, 5.0, 13), (5.0, 6.0, 9), (2.5, 3.0, 6), (6.0, 8.0, 4), (2.0, 2.5, 2)]


def _yield_level(m) -> Optional[Rule]:
    y = m.get("yield")
    if y is None:
        return None
    pts = next((p for lo, hi, p in YIELD_LEVEL_TIERS if lo <= y < hi), 0)
    return Rule(VALUATION, 13, pts, 3.0 <= y < 6.0,
                f"利回りの水準: {y:.2f}%(3〜5%が最も高評価。6%以上は、減配リスクの面から加点しない)")


def _yield_position(m) -> Optional[Rule]:
    blend = _yield_blend(m)
    if blend is None:
        return None
    pts = _tier(blend, [(80, 4), (70, 3), (60, 2), (50, 1)])
    parts = " / ".join(f"{n} 上位{100 - v:.0f}%" for n, v in
                       (("3年", m.get("yield_pct_3y")), ("5年", m.get("yield_pct_5y")),
                        (f"{m['yield_years']:g}年" if m.get("yield_years") else "10年", m.get("yield_percentile")))
                       if v is not None)
    return Rule(VALUATION, 4, pts, blend >= FAV_YIELD_POS, f"利回りの位置: {parts}(平均 {m['yield_avg']:.2f}%)")


def _per_vs_self(m) -> Optional[Rule]:
    r = m.get("per_vs_self")
    if r is None:
        return None
    pts = _tier(r, [(0.7, 7), (0.85, 5), (1.0, 3), (1.15, 1)], reverse=True)
    return Rule(VALUATION, 7, pts, r <= FAV_VS_SELF,
                f"PERは自身の過去{m['per_hist_n']}期の中央値({m['per_median']:.1f}倍)の{r:.2f}倍")


def _pbr_vs_self(m) -> Optional[Rule]:
    r = m.get("pbr_vs_self")
    if r is None:
        return None
    pts = _tier(r, [(0.7, 5), (0.85, 4), (1.0, 2), (1.15, 1)], reverse=True)
    return Rule(VALUATION, 5, pts, r <= FAV_VS_SELF,
                f"PBRは自身の過去{m['pbr_hist_n']}期の中央値({m['pbr_median']:.2f}倍)の{r:.2f}倍")


def _price_position(m) -> Optional[Rule]:
    pos, dd = m.get("price_pos"), m.get("drawdown_3y")
    if pos is None and dd is None:
        return None
    pts = (_tier(pos, [(30, 3), (50, 2), (70, 1)], reverse=True) if pos is not None else 0) \
        + (_tier(dd, [(-30, 3), (-20, 2), (-10, 1)], reverse=True) if dd is not None else 0)
    parts = []
    if pos is not None:
        parts.append(f"10年レンジの下から{pos:.0f}%")
    if dd is not None:
        parts.append(f"3年高値から{dd:+.0f}%")
    return Rule(VALUATION, 6, pts, pos is not None and pos <= FAV_PRICE_POS, "株価位置: " + " / ".join(parts))


def _per(m) -> Optional[Rule]:
    per = m.get("per")
    if not per or per <= 0:
        return None
    pts = _tier(per, [(12, 3), (15, 2), (20, 1)], reverse=True)
    return Rule(VALUATION, 3, pts, per <= 15, f"PER {per:.1f}倍(15倍以下で割安目安)")


def _pbr(m) -> Optional[Rule]:
    pbr = m.get("pbr")
    if not pbr or pbr <= 0:
        return None
    pts = _tier(pbr, [(1.0, 3), (1.5, 2), (2.0, 1)], reverse=True)
    return Rule(VALUATION, 3, pts, pbr <= 1.5, f"PBR {pbr:.2f}倍(1.5倍以下で割安目安)")


def _sector_relative(m) -> Optional[Rule]:
    rel = [v for v in (m.get("per_vs_sector"), m.get("pbr_vs_sector")) if v is not None]
    if not rel:
        return None
    avg = sum(rel) / len(rel)
    per, pbr = m.get("per_vs_sector"), m.get("pbr_vs_sector")
    parts = " / ".join(f"{n} {v:.2f}倍" for n, v in (("PER", per), ("PBR", pbr)) if v is not None)
    return Rule(VALUATION, 4, _tier(avg, [(0.8, 4), (1.0, 3), (1.2, 1)], reverse=True), avg <= 1.0,
                f"同業中央値比 {parts}(1倍未満は同業より割安)")


# --- 配当の安定性(13) ---
def _nocut(m) -> Rule:
    ns = m.get("nocut_years", 0)
    return Rule(STABILITY, 3, _tier(ns, [(10, 3), (5, 2), (3, 1)]), ns >= 5, f"非減配 {ns}年")


def _payout(m) -> Optional[Rule]:
    po = m.get("payout")
    if po is None or po <= 0:
        return None
    pts = _tier(po, [(50, 5), (70, 3), (90, 1)], reverse=True)
    return Rule(STABILITY, 5, pts, po <= 70, f"配当性向 {po:.0f}%(70%以下で余力あり)")


def _earnings_stable(m) -> Optional[Rule]:
    st = m.get("earnings_stable")
    if st is None:
        return None
    return Rule(STABILITY, 4, 4 if st else 0, st, "直近4〜5期の純利益は、すべてプラス(黒字)" if st else "直近4〜5期の純利益に、マイナス(赤字)の期がある")


def _increase(m) -> Rule:
    n = m.get("increase_years", 0)
    return Rule(STABILITY, 1, _tier(n, [(3, 1)]), n >= 3, f"連続増配 {n}年")


# --- 財務健全性(8) ---
def _debt_to_equity(m) -> Optional[Rule]:
    v = m.get("debt_to_equity")
    if v is None or v < 0:
        return None
    return Rule(HEALTH, 4, _tier(v, [(50, 4), (100, 3), (200, 1)], reverse=True), v <= 100, f"有利子負債/自己資本 {v:.0f}%(100%以下が目安)")


def _current_ratio(m) -> Optional[Rule]:
    v = m.get("current_ratio")
    if v is None or v <= 0:
        return None
    return Rule(HEALTH, 4, _tier(v, [(1.5, 4), (1.0, 2), (0.8, 1)]), v >= 1.0, f"流動比率 {v:.2f}(1以上で短期の支払い余力あり)")


# --- 配当のキャッシュ裏付け(8) ---
def _fcf_coverage(m) -> Optional[Rule]:
    v = m.get("fcf_coverage")
    if v is None:
        return None
    pts = 8 if v >= 2 else 6 if v >= 1.2 else 3 if v >= 1 else 0
    return Rule(CASHFLOW, 8, pts, v >= 1, f"フリーCFによる配当カバー {v:.1f}倍(1倍以上で配当を賄えている)")


# --- 成長性(8) ---
def _dividend_cagr(m) -> Optional[Rule]:
    g = m.get("dividend_cagr")
    if g is None:
        return None
    return Rule(GROWTH, 3, _tier(g, [(7, 3), (3, 2), (0, 1)]), g >= 3, f"配当の年平均成長率 {g:+.1f}%")


def _revenue_growth(m) -> Optional[Rule]:
    g = m.get("revenue_growth")
    if g is None:
        return None
    return Rule(GROWTH, 2, _tier(g, [(5, 2), (0, 1)]), g >= 0, f"売上成長 {g:+.1f}%")


def _earnings_growth(m) -> Optional[Rule]:
    g = m.get("earnings_growth")
    if g is None:
        return None
    return Rule(GROWTH, 3, _tier(g, [(10, 3), (0, 2)]), g >= 0, f"利益成長 {g:+.1f}%")


# --- 収益性(6) ---
def _roe(m) -> Optional[Rule]:
    v = m.get("roe")
    if v is None:
        return None
    return Rule(QUALITY, 4, _tier(v, [(10, 4), (8, 3), (5, 1)]), v >= 8, f"ROE {v:.1f}%(8%以上が目安)")


def _op_margin(m) -> Optional[Rule]:
    v = m.get("op_margin")
    if v is None:
        return None
    return Rule(QUALITY, 2, _tier(v, [(10, 2), (5, 1)]), v >= 5, f"営業利益率 {v:.1f}%")


# --- タイミング(8) ---
def _ma200(m) -> Optional[Rule]:
    dev = m.get("ma200_dev")
    if dev is None:
        return None
    return Rule(TIMING, 3, _tier(dev, [(-5, 3), (0, 2), (10, 1)], reverse=True), dev <= 0, f"株価は200日移動平均比 {dev:+.1f}%")


def _rsi(m) -> Optional[Rule]:
    v = m.get("rsi14")
    if v is None:
        return None
    return Rule(TIMING, 3, _tier(v, [(30, 3), (40, 2), (50, 1)], reverse=True), v <= 40, f"RSI(14日) {v:.0f}(30以下は売られすぎの目安)")


def _pos52(m) -> Optional[Rule]:
    pos = m.get("pos52")
    if pos is None:
        return None
    return Rule(TIMING, 2, _tier(pos, [(30, 2), (60, 1)], reverse=True), pos <= 60, f"52週レンジの下から {pos:.0f}%の位置")


# --- 株価の安定性・流動性(4) ---
def _volatility(m) -> Optional[Rule]:
    v = m.get("volatility")
    if v is None:
        return None
    return Rule(MARKET, 2, _tier(v, [(20, 2), (30, 1)], reverse=True), v <= 30, f"株価の年率変動 {v:.0f}%(30%以下で安定)")


def _liquidity(m) -> Optional[Rule]:
    t = m.get("avg_turnover")
    if t is None:
        return None
    pts = 2 if t >= 1e8 else 1 if t >= 3e7 else 0
    return Rule(MARKET, 2, pts, t >= 3e7, f"1日平均売買代金 {t / 1e8:.2f}億円(3,000万円以上で売買しやすい)")


RULES: list[Callable[[dict], Optional[Rule]]] = [
    _yield_level, _yield_position, _per_vs_self, _pbr_vs_self, _price_position, _per, _pbr, _sector_relative,
    _nocut, _payout, _earnings_stable, _increase,
    _debt_to_equity, _current_ratio,
    _fcf_coverage,
    _dividend_cagr, _revenue_growth, _earnings_growth,
    _roe, _op_margin,
    _ma200, _rsi, _pos52,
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
        w.append("直近の決算期の純利益がマイナス(赤字)です")
    if m.get("nocut_years", 0) < 3 and m.get("annual_years", 0) >= 4:
        w.append("直近3年以内に減配があります")
    t = m.get("avg_turnover")
    if t is not None and t < 1e7:
        w.append(f"1日平均売買代金が{t / 1e4:.0f}万円と小さく、売買しにくい可能性があります")
    return w


GATE_MIN_FAVORABLE = 2


def valuation_gate(m: dict) -> dict:
    """過去比較の物差し(利回り・PER・PBR・株価位置)のうち、割安を示すものが2つ以上あるか。

    使える物差しが1つしかない場合はそれが割安なら通す。1つもなければ通さない(新規上場などで過去比較ができない)。
    """
    blend, per_r, pbr_r, pos = _yield_blend(m), m.get("per_vs_self"), m.get("pbr_vs_self"), m.get("price_pos")
    checks = [
        ("利回り", None if blend is None else blend >= FAV_YIELD_POS),
        ("PER", None if per_r is None else per_r <= FAV_VS_SELF),
        ("PBR", None if pbr_r is None else pbr_r <= FAV_VS_SELF),
        ("株価位置", None if pos is None else pos <= FAV_PRICE_POS),
    ]
    avail = [(n, ok) for n, ok in checks if ok is not None]
    favorable = [n for n, ok in avail if ok]
    need = min(GATE_MIN_FAVORABLE, len(avail))
    passed = bool(avail) and len(favorable) >= need
    return {"passed": passed, "favorable": favorable, "available": [n for n, _ in avail], "need": need}


def size_limit(m: dict) -> dict:
    """時価総額が下限未満なら limited=True(買い時にしない)。取れない(None)ときは、除かない。"""
    cap = m.get("market_cap")
    return {"limited": cap is not None and cap < BUY_MIN_MARKET_CAP, "market_cap": cap, "min": BUY_MIN_MARKET_CAP}


def label_for(score: int) -> str:
    return LABEL_BUY if score >= THRESHOLD_BUY else LABEL_CONSIDER if score >= THRESHOLD_CONSIDER else LABEL_WAIT


def buy_signal(m: dict) -> dict:
    """{score, label, reasons, categories, warnings}。投資助言ではなく目安。"""
    rules = [r for r in (rule(m) for rule in RULES) if r]
    total = sum(r.max_pts for r in rules)
    raw = round(sum(r.pts for r in rules) / total * 100) if total else 0
    warnings = warnings_for(m)
    gate = valuation_gate(m)
    size = size_limit(m)
    score = min(raw, WARNING_CAP) if (warnings or not gate["passed"] or size["limited"]) else raw
    categories = []
    for key, label in CATEGORY_LABELS.items():
        rs = [r for r in rules if r.category == key]
        if rs:
            categories.append({"key": key, "label": label, "score": sum(r.pts for r in rs), "max": sum(r.max_pts for r in rs)})
    return {
        "score": score, "label": label_for(score), "raw_score": raw,
        "reasons": [{"ok": r.ok, "text": r.text, "category": r.category} for r in rules],
        "categories": categories, "warnings": warnings, "gate": gate, "size_limit": size,
    }
