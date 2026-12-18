"""tickers.json の、配当方針の欄が、決まった形になっているかを確かめる(調べた結果を入れるときの、書き間違いを防ぐ)。"""
import json
import re
from pathlib import Path

from pipeline import metrics

TICKERS = json.loads((Path(__file__).resolve().parent.parent / "tickers.json").read_text())
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def test_policy_fields_passes_only_known_types():
    raw = {"policy_type": "累進配当", "policy_target": "配当性向40%以上", "policy_source": "https://example.com/ir", "policy_checked": "2026-12-18"}
    assert metrics.policy_fields(raw) == raw
    assert metrics.policy_fields({"policy_type": "累進配当"}) == {"policy_type": "累進配当"}       # 空の項目は出さない
    assert metrics.policy_fields({"policy_type": "あやしい", "policy_source": "https://x"}) == {}   # 決まった名前以外は、種類なし
    assert metrics.policy_fields({"policy": "手動のメモだけ"}) == {}                                 # 種類がなければ、何も出さない


def test_tickers_policy_entries_are_well_formed():
    codes = [t["code"] for t in TICKERS]
    assert len(codes) == len(set(codes)), "コードの重複"
    for t in TICKERS:
        ty = t.get("policy_type")
        if ty is None:
            assert not any(k in t for k in ("policy_target", "policy_source", "policy_checked")), f"{t['code']}: 種類なしで、出典などがある"
            continue
        assert ty in metrics.POLICY_TYPES, f"{t['code']}: 種類が決まった名前でない: {ty}"
        if ty == "未確認":
            continue
        assert (t.get("policy") or "").strip(), f"{t['code']}: 方針の文章がない"
        assert str(t.get("policy_source", "")).startswith("https://"), f"{t['code']}: 出典のURL(https)がない"
        assert DATE.match(str(t.get("policy_checked", ""))), f"{t['code']}: 確認日(YYYY-MM-DD)がない"
        assert len(t["policy"]) <= 120, f"{t['code']}: 方針の文章が長すぎる(120字まで)"
