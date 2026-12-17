"""画面の基準の説明(src/lib/criteriaNotes.ts)の数字が、pipeline の値とずれていないか。"""
import re
from pathlib import Path

from pipeline import scoring

LIB = Path(__file__).resolve().parent.parent / "src" / "lib"
TS = (LIB / "criteriaNotes.ts").read_text(encoding="utf-8")
WORDING = (LIB / "wording.ts").read_text(encoding="utf-8")


def _num(name):
    m = re.search(rf"\b{name}:\s*(\d+)", TS)
    assert m, name
    return int(m.group(1))


def test_thresholds_and_cap_match_pipeline():
    assert f'["候補", "{scoring.THRESHOLD_BUY}点以上"]' in TS
    assert f'["注目", "素点が{scoring.THRESHOLD_CONSIDER}〜{scoring.THRESHOLD_BUY - 1}点"]' in TS
    assert f'["条件待ち", "素点は{scoring.THRESHOLD_BUY}点以上' in TS
    m = re.search(r"TIER_BUY_MIN = (\d+)", WORDING)
    assert m and int(m.group(1)) == scoring.THRESHOLD_BUY
    assert f'["様子見", "{scoring.THRESHOLD_WAIT}〜{scoring.THRESHOLD_CONSIDER - 1}点"]' in TS
    assert f'["見送り", "{scoring.THRESHOLD_WAIT}点未満"]' in TS
    assert _num("cap") == scoring.WARNING_CAP


def test_gate_minimums_match_pipeline():
    assert _num("stabilityMin") == scoring.STABILITY_MIN
    assert _num("growthMin") == scoring.GROWTH_MIN
    assert _num("marketCapOku") * 1e8 == scoring.BUY_MIN_MARKET_CAP
