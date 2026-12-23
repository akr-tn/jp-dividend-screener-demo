"""前回の更新からの変化(通知)。更新のたびに、前の stocks.json と新しい結果を比べて、public/data/changes.json に残す。

見つけるもの: 「候補」(買い時)への到達・判定の変化・新しい警告・目安利回り(買い時の利回り)への到達・減配リスクの変化(低・中・高)・ウォッチ銘柄の減配や無配。
アプリ内で見るだけ。外部へのメール・Slack 通知はしない。直近 KEEP_RUNS 回の更新分を残す(同じ日に何度更新しても、前の通知が消えない)。
"""
import json

KEEP_RUNS = 10
RISK_RANK = {"低": 0, "中": 1, "高": 2}                               # 減配リスク。大きいほど、危険
LABEL_RANK = {"見送り": 0, "様子見": 1, "検討": 2, "買い時": 3}   # 内部のラベル。画面では 候補/注目/様子見/見送り


def _label(s):
    return (s.get("signal") or {}).get("label")


def _pct(a, b):
    return None if not a or b is None else (b - a) / a * 100


def why_changed(prev: dict, new: dict) -> list[str]:
    """なぜ、そうなったか。前回との、数字の違いを、短い文にして並べる(判定の点を動かした観点・株価・利回り・年間配当・優良)。
    詳しいルールごとの点は、更新のたびに上書きされるので、ここでは、一覧にある値だけで説明する。"""
    out = []
    sp, sn = prev.get("signal") or {}, new.get("signal") or {}
    if sp.get("score") is not None and sn.get("score") is not None and sp["score"] != sn["score"]:
        out.append(f"総合点 {sp['score']}→{sn['score']}")
    cp = {c.get("key"): c for c in sp.get("categories") or []}
    moves = []
    for c in sn.get("categories") or []:
        a = (cp.get(c.get("key")) or {}).get("score")
        if a is not None and c.get("score") is not None and c["score"] != a:
            moves.append((abs(c["score"] - a), c["score"] - a, c.get("label") or c.get("key")))
    for _, d, label in sorted(moves, reverse=True)[:2]:
        out.append(f"{label} {d:+d}点")
    mp, mn = prev.get("metrics") or {}, new.get("metrics") or {}
    px = _pct(mp.get("price"), mn.get("price"))
    if px is not None and abs(px) >= 1:
        out.append(f"株価 {px:+.1f}%({mp['price']:,.0f}→{mn['price']:,.0f}円)")
    if mp.get("yield") is not None and mn.get("yield") is not None and abs(mn["yield"] - mp["yield"]) >= 0.05:
        out.append(f"利回り {mp['yield']:.2f}→{mn['yield']:.2f}%")
    dv = _pct(mp.get("ttm_dividend"), mn.get("ttm_dividend"))
    if dv is not None and abs(dv) >= 1:
        out.append(f"年間配当 {dv:+.1f}%({mp['ttm_dividend']:g}→{mn['ttm_dividend']:g}円)")
    if bool(prev.get("quality")) != bool(new.get("quality")):
        out.append("優良銘柄に追加" if new.get("quality") else "優良銘柄から外れた")
    return out


def cut_state(s: dict):
    """ウォッチ銘柄の減配・無配の状態 → (印, 理由)。なければ None。画面の src/lib/cutAlert.ts と同じ考え方(適時開示は、画面側だけで見る)"""
    m = s.get("metrics") or {}
    paid = bool(m.get("dividend_last"))
    company = m.get("est_src") == "company" and m.get("est_dividend") is not None
    est, fy = m.get("est_dividend"), m.get("fy_dividend")
    if paid and company and est == 0:
        return "無配予想", "決算短信の今期の予想が、0円です"
    if paid and not m.get("ttm_dividend"):
        return "無配", "直近12か月に、配当がありません"
    if company and fy and est < fy * 0.999:
        return "減配予想", f"決算短信の今期の予想 {est:g}円 が、前期の {fy:g}円 より少ない"
    chg = m.get("div_chg_fy")
    if chg is not None and chg < 0:
        return "前期減配", f"直近の確定した期の年間配当が、その前の期より {abs(chg):.1f}% 少ない"
    return None


def diff_stock(prev: dict, new: dict) -> list[dict]:
    """1銘柄の、前回との違い。kind: buy(候補に到達)/ label(判定が変わった)/ warning(新しい警告)/ target(目安利回りに到達)/ risk(減配リスクが変わった)"""
    ev = []
    base = {"code": new["code"], "name": new.get("name")}
    if new.get("watch"):
        cp, cn = cut_state(prev), cut_state(new)
        if cn and (cp is None or cp[0] != cn[0]):      # 新しく付いた・内容が変わったときだけ
            ev.append({**base, "kind": "cut", "reason": f"{cn[0]}: {cn[1]}"})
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
    rp, rn = (prev.get("cut_risk") or {}).get("level"), (new.get("cut_risk") or {}).get("level")
    if rp in RISK_RANK and rn in RISK_RANK and rp != rn:      # どちらかが判定不可(None)のときは、変化に数えない
        ev.append({**base, "kind": "risk", "risk_from": rp, "risk_to": rn, "worse": RISK_RANK[rn] > RISK_RANK[rp],
                   "risk_pts": [(prev.get("cut_risk") or {}).get("pts"), (new.get("cut_risk") or {}).get("pts")]})
    tp = (prev.get("metrics") or {}).get("to_buy_pct")
    tn = (new.get("metrics") or {}).get("to_buy_pct")
    if tp is not None and tn is not None and tp > 0 >= tn:      # 目安の株価まで下がる必要があった(正)のが、届いた(0以下)
        ev.append({**base, "kind": "target", "yield": (new.get("metrics") or {}).get("yield"),
                   "buy_yield": (new.get("metrics") or {}).get("buy_yield")})
    if ev:
        why = why_changed(prev, new)       # 同じ銘柄の通知は、同じ理由を共有する
        for e in ev:
            e["why"] = why
    return ev


def diff_all(prev_stocks: list[dict], new_stocks: list[dict]) -> list[dict]:
    old = {s["code"]: s for s in prev_stocks}
    out = []
    for s in new_stocks:
        p = old.get(s["code"])
        if p is not None:
            out.extend(diff_stock(p, s))
    order = {"cut": -1, "buy": 0, "target": 1, "warning": 2, "risk": 3, "label": 4}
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
