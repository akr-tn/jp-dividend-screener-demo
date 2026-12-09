"""買い時スコア(0〜100の目安)。ルールを1つずつ関数にして、閾値は定数で調整できる。

取得できなかった指標のルールは対象外とし、満点を合計して正規化する。
"""
from typing import Callable, NamedTuple, Optional

LABEL_BUY, LABEL_CONSIDER, LABEL_WAIT = "買い時", "検討", "様子見"
THRESHOLD_BUY, THRESHOLD_CONSIDER = 70, 50


class Rule(NamedTuple):
    max_pts: int
    pts: int
    ok: bool
    text: str


def _yield_percentile(m) -> Optional[Rule]:
    pct = m.get("yield_percentile")
    if pct is None:
        return None
    pts = 35 if pct >= 70 else 25 if pct >= 50 else 12 if pct >= 30 else 0
    return Rule(35, pts, pct >= 50, f"利回りは過去5年の上位{100 - pct}%水準(平均 {m['yield_avg5']:.2f}%)")


def _per(m) -> Optional[Rule]:
    per = m.get("per")
    if not per or per <= 0:
        return None
    return Rule(10, 10 if per <= 15 else 5 if per <= 20 else 0, per <= 15, f"PER {per:.1f}倍(15倍以下で割安目安)")


def _pbr(m) -> Optional[Rule]:
    pbr = m.get("pbr")
    if not pbr or pbr <= 0:
        return None
    return Rule(10, 10 if pbr <= 1.5 else 5 if pbr <= 2 else 0, pbr <= 1.5, f"PBR {pbr:.2f}倍(1.5倍以下で割安目安)")


def _ma200(m) -> Optional[Rule]:
    dev = m.get("ma200_dev")
    if dev is None:
        return None
    pts = 15 if dev <= -5 else 10 if dev <= 0 else 5 if dev <= 10 else 0
    return Rule(15, pts, dev <= 0, f"株価は200日移動平均比 {dev:+.1f}%")


def _payout(m) -> Optional[Rule]:
    po = m.get("payout")
    if po is None or po <= 0:
        return None
    return Rule(15, 15 if po <= 60 else 8 if po <= 80 else 0, po <= 60, f"配当性向 {po:.0f}%(60%以下で余力あり)")


def _nocut(m) -> Optional[Rule]:
    ns = m.get("nocut_years", 0)
    return Rule(15, 15 if ns >= 10 else 8 if ns >= 5 else 0, ns >= 5, f"非減配 {ns}年")


RULES: list[Callable[[dict], Optional[Rule]]] = [_yield_percentile, _per, _pbr, _ma200, _payout, _nocut]


def label_for(score: int) -> str:
    return LABEL_BUY if score >= THRESHOLD_BUY else LABEL_CONSIDER if score >= THRESHOLD_CONSIDER else LABEL_WAIT


def buy_signal(m: dict):
    """(スコア, ラベル, 根拠リスト)。投資助言ではなく目安。"""
    rules = [r for r in (rule(m) for rule in RULES) if r]
    total = sum(r.max_pts for r in rules)
    score = round(sum(r.pts for r in rules) / total * 100) if total else 0
    return score, label_for(score), [{"ok": r.ok, "text": r.text} for r in rules]
