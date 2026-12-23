"""前回の更新からの変化(通知)。更新のたびに、前の stocks.json と新しい結果を比べて、public/data/changes.json に残す。

見つけるもの: 「候補」(買い時)への到達・判定の変化・新しい警告・目安利回り(買い時の利回り)への到達・減配リスクの変化(低・中・高)・ウォッチ銘柄の減配や無配。
アプリ内の通知タブに出す。買い時と減配は、pipeline/notify.py が、Discord にも送る(設定したとき)。直近 KEEP_RUNS 回の更新分を残す(同じ日に何度更新しても、前の通知が消えない)。
"""
import json
import re

from .livelog import tier_of

KEEP_RUNS = 10
TIER_LABEL = {"q": "買い時", "b": "買い時", "c": "検討", "w": "様子見", "x": "見送り"}
RISK_RANK = {"低": 0, "中": 1, "高": 2}                               # 減配リスク。大きいほど、危険
LABEL_RANK = {"見送り": 0, "様子見": 1, "検討": 2, "買い時": 3}   # 内部のラベル。画面では 候補/注目/様子見/見送り


def _label(s):
    return (s.get("signal") or {}).get("label")


def warning_kind(w: str) -> str:
    """警告の種類。文の中の数字だけが違うもの(売買代金が839万円→842万円など)は、同じ警告とみなす"""
    return re.sub(r"[-+]?[\d.,]+", "#", w)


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
    """減配・無配の状態 → (印, 理由)。なければ None。画面の src/lib/cutAlert.ts と同じ考え方(適時開示は、画面側だけで見る)"""
    m = s.get("metrics") or {}
    paid = bool(m.get("dividend_last"))
    company = m.get("est_src") == "company" and m.get("est_dividend") is not None
    est, fy = m.get("est_dividend"), m.get("fy_base") or m.get("fy_dividend")      # 特別配当らしい上乗せは、除いて比べる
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
    cp, cn = cut_state(prev), cut_state(new)      # 保有銘柄はサーバーが知らないので、全銘柄で記録し、画面で絞る
    if cn and (cp is None or cp[0] != cn[0]):      # 新しく付いた・内容が変わったときだけ
        push = bool(new.get("watch")) or _label(prev) == "買い時"      # Discord に送るのは、ウォッチ銘柄と、候補だった銘柄
        ev.append({**base, "kind": "cut", "reason": f"{cn[0]}: {cn[1]}", "push": push})
    lp, ln = _label(prev), _label(new)
    if lp and ln and lp != ln:
        if ln == "買い時":
            ev.append({**base, "kind": "buy", "from": lp, "to": ln})
        else:
            ev.append({**base, "kind": "label", "from": lp, "to": ln, "up": LABEL_RANK.get(ln, 0) > LABEL_RANK.get(lp, 0)})
    wp = {warning_kind(w) for w in (prev.get("signal") or {}).get("warnings") or []}
    added = [w for w in (new.get("signal") or {}).get("warnings") or [] if warning_kind(w) not in wp]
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
    return _sorted(out)


def confirm_tiers(prev_stocks: list[dict], new_stocks: list[dict], state: dict) -> list[dict]:
    """判定(厳選・候補・注目…)の変化を、2営業日続けて同じになったときだけ、変化として返す。[{code, from, to, was}]。state(notify_state.json)を書き換える。
    1日だけの行き来(65点→64点→65点など)を、知らせないため。同じ終値での更新は、何度あっても1日と数える。株価の日付がないときは、すぐに変化とする。
    state["tiers"][コード] = {t: 確認済みの判定, s・px・y: そのときの点・株価・利回り, p・d: 確認待ちの判定と、最初に見た日}"""
    old, prev = state.get("tiers") or {}, {s["code"]: s for s in prev_stocks}
    tiers, out = {}, []

    def snap(s):
        m = s.get("metrics") or {}
        return {"t": tier_of(s), "s": (s.get("signal") or {}).get("score"), "px": m.get("price"), "y": m.get("yield")}

    for s in new_stocks:
        code, now = s["code"], snap(s)
        day = (s.get("metrics") or {}).get("price_date")
        ack = old.get(code) or (snap(prev[code]) if code in prev else now)
        base = {k: ack.get(k) for k in ("t", "s", "px", "y")}
        if now["t"] == ack["t"]:
            tiers[code] = base
        elif not day or (ack.get("p") == now["t"] and ack.get("d") and day > ack["d"]):
            tiers[code] = now
            out.append({"code": code, "from": ack["t"], "to": now["t"], "was": base})
        else:
            tiers[code] = {**base, "p": now["t"], "d": ack["d"] if ack.get("p") == now["t"] else day}
    state["tiers"] = tiers
    return out


def _tier_event(t: dict, s: dict) -> dict | None:
    """確認できた判定の変化 → 通知。候補と厳選の間の動きは、画面の通知には出さない(データ上の判定は、同じ「買い時」)"""
    a, b = TIER_LABEL[t["from"]], TIER_LABEL[t["to"]]
    if a == b:
        return None
    ev = {"code": s["code"], "name": s.get("name"), "from": a, "to": b}
    ev.update({"kind": "buy"} if b == "買い時" else {"kind": "label", "up": LABEL_RANK[b] > LABEL_RANK[a]})
    was = t["was"]
    ev["why"] = why_changed({"signal": {"score": was.get("s")}, "metrics": {"price": was.get("px"), "yield": was.get("y")}, "quality": s.get("quality")}, s)
    return ev


def _drop_repeats(events: list[dict], runs: list[dict]) -> list[dict]:
    """残っている履歴(直近 KEEP_RUNS 回)で、もう知らせたもの(同じ銘柄の、同じ種類の警告・目安利回りへの到達)を除く。境目での出入りを、何度も知らせないため"""
    past = [e for r in runs for e in r.get("events") or []]
    warned = {(e["code"], warning_kind(w)) for e in past if e["kind"] == "warning" for w in e.get("warnings") or []}
    reached = {e["code"] for e in past if e["kind"] == "target"}
    out = []
    for e in events:
        if e["kind"] == "warning":
            left = [w for w in e["warnings"] if (e["code"], warning_kind(w)) not in warned]
            if not left:
                continue
            e = {**e, "warnings": left}
        elif e["kind"] == "target" and e["code"] in reached:
            continue
        out.append(e)
    return out


def _sorted(events: list[dict]) -> list[dict]:
    order = {"cut": -1, "buy": 0, "target": 1, "warning": 2, "risk": 3, "label": 4}
    return sorted(events, key=lambda e: (order[e["kind"]], e["code"]))


def build_changes(prev_dataset: dict | None, prev_changes: dict | None, new_stocks: list[dict], generated_at: str | None,
                  generated: str, sample: bool, state: dict | None = None, transitions: list | None = None) -> dict | None:
    """changes.json の中身。state(通知の状態)を渡すと、判定の変化は、2営業日続いたものだけになり、確認できた変化を transitions に足す。
    前回のデータがない・サンプル/モックのときは None(通知は作らない)"""
    if sample or not prev_dataset or prev_dataset.get("sample") or prev_dataset.get("mock"):
        return None
    prev_stocks = prev_dataset.get("stocks") or []
    events = diff_all(prev_stocks, new_stocks)
    if state is not None:
        confirmed = confirm_tiers(prev_stocks, new_stocks, state)
        by_code = {s["code"]: s for s in new_stocks}
        events = _sorted([e for e in events if e["kind"] not in ("buy", "label")]
                         + [e for t in confirmed if (e := _tier_event(t, by_code[t["code"]]))])
        if transitions is not None:
            transitions += confirmed
    runs = list((prev_changes or {}).get("runs") or [])
    key = generated_at or generated
    if runs and runs[0].get("at") == key:      # 同じ更新を、二度、数えない
        runs = runs[1:]
    events = _drop_repeats(events, runs[:KEEP_RUNS - 1])
    runs.insert(0, {"at": key, "prev_at": prev_dataset.get("generated_at") or prev_dataset.get("generated"), "events": events})
    return {"runs": runs[:KEEP_RUNS]}


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None
