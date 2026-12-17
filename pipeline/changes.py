"""前回の更新からの変化(通知)。更新のたびに、前の stocks.json と新しい結果を比べて、public/data/changes.json に残す。

見つけるもの: 「候補」(買い時)への到達・判定の変化・新しい警告・目安利回り(買い時の利回り)への到達。
アプリ内で見るだけ。外部へのメール・Slack 通知はしない。直近 KEEP_RUNS 回の更新分を残す(同じ日に何度更新しても、前の通知が消えない)。
"""
import json

KEEP_RUNS = 10
LABEL_RANK = {"見送り": 0, "様子見": 1, "検討": 2, "買い時": 3}   # 内部のラベル。画面では 候補/注目/様子見/見送り


def _label(s):
    return (s.get("signal") or {}).get("label")


def diff_stock(prev: dict, new: dict) -> list[dict]:
    """1銘柄の、前回との違い。kind: buy(候補に到達)/ label(判定が変わった)/ warning(新しい警告)/ target(目安利回りに到達)"""
    ev = []
    base = {"code": new["code"], "name": new.get("name")}
    lp, ln = _label(prev), _label(new)
    if lp and ln and lp != ln:
        if ln == "買い時":
            ev.append({**base, "kind": "buy", "from": lp, "to": ln})
        else:
            ev.append({**base, "kind": "label", "from": lp, "to": ln, "up": LABEL_RANK.get(ln, 0) > LABEL_RANK.get(lp, 0)})
    wp = set((prev.get("signal") or {}).get("warnings") or [])
    added = [w for w in (new.get("signal") or {}).get("warnings") or [] if w not in wp]
    if added:
        ev.append({**base, "kind": "warning", "warnings": added})
    tp = (prev.get("metrics") or {}).get("to_buy_pct")
    tn = (new.get("metrics") or {}).get("to_buy_pct")
    if tp is not None and tn is not None and tp > 0 >= tn:      # 目安の株価まで下がる必要があった(正)のが、届いた(0以下)
        ev.append({**base, "kind": "target", "yield": (new.get("metrics") or {}).get("yield"),
                   "buy_yield": (new.get("metrics") or {}).get("buy_yield")})
    return ev


def diff_all(prev_stocks: list[dict], new_stocks: list[dict]) -> list[dict]:
    old = {s["code"]: s for s in prev_stocks}
    out = []
    for s in new_stocks:
        p = old.get(s["code"])
        if p is not None:
            out.extend(diff_stock(p, s))
    order = {"buy": 0, "target": 1, "warning": 2, "label": 3}
    out.sort(key=lambda e: (order[e["kind"]], e["code"]))
    return out


def build_changes(prev_dataset: dict | None, prev_changes: dict | None, new_stocks: list[dict], generated_at: str | None,
                  generated: str, sample: bool) -> dict | None:
    """changes.json の中身。前回のデータがない・サンプル/モックのときは None(通知は作らない)"""
    if sample or not prev_dataset or prev_dataset.get("sample") or prev_dataset.get("mock"):
        return None
    events = diff_all(prev_dataset.get("stocks") or [], new_stocks)
    runs = list((prev_changes or {}).get("runs") or [])
    key = generated_at or generated
    if runs and runs[0].get("at") == key:      # 同じ更新を、二度、数えない
        runs = runs[1:]
    runs.insert(0, {"at": key, "prev_at": prev_dataset.get("generated_at") or prev_dataset.get("generated"), "events": events})
    return {"runs": runs[:KEEP_RUNS]}


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None
