"""スマホへの通知(Discord)。買い時になった銘柄と、減配・無配を知らせる。

流れ: 更新のたびに(pipeline/config.py の write_dataset・fetch.py)、知らせるものを data/notify_state.json の outbox に足す
→ 公開の手順(.github/workflows/pages.yml)で `python -m pipeline.notify` が送り、送れた分を消す。送れなければ残り、次の更新でもう一度送る。

知らせるもの(絞っている。多いと、読まなくなるため):
- 買い時: 終値で2営業日続けて「厳選」になった銘柄(全銘柄)と、「候補」になったウォッチ銘柄
- 減配: ウォッチ銘柄と候補の、会社予想の減配・無配、適時開示の減配・無配(こちらは、待たずに知らせる)

送り先は、環境変数 DISCORD_WEBHOOK_URL(GitHub の Secrets)。URLを知っている人は誰でも書き込めるので、ログにも、ファイルにも出さない。
保有・お気に入りは、ブラウザの中だけにあるので、ここでは使えない(使わない)。
"""
import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import date, timedelta

from . import config

HOOK = re.compile(r"https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+")
LIMIT = 1900              # 1通の長さ(Discord の上限は2000字)
DISCLOSURE_DAYS = 3       # 適時開示は、これより古いものを、あとから知らせない
KEEP_SENT_DAYS = 90       # 知らせた開示の id を、覚えておく日数


def load(path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")


def _buy_item(s: dict, tier: str) -> dict:
    m = s.get("metrics") or {}
    q = (((m.get("quarter_yoy") or {}).get("items") or {}).get("net_income") or {}).get("pct")
    return {"type": "buy", "code": s["code"], "name": s.get("name"), "tier": "厳選" if tier == "q" else "候補", "day": m.get("price_date"),
            "price": m.get("price"), "yield": m.get("yield"), "est_yield": m.get("est_yield") if m.get("est_src") == "company" else None,
            "nocut": m.get("nocut_years"), "payout": m.get("payout"), "risk": (s.get("cut_risk") or {}).get("level"), "ni_yoy": q}


def queue(state: dict, transitions: list[dict], events: list[dict], stocks: list[dict]) -> None:
    """確認できた判定の変化(changes.confirm_tiers)と、減配・無配の通知(kind が cut)を、outbox に足す"""
    by, box = {s["code"]: s for s in stocks}, state.setdefault("outbox", [])
    for t in transitions:
        s = by[t["code"]]
        if t["to"] == "q" or (t["to"] == "b" and t["from"] != "q" and s.get("watch")):
            box.append(_buy_item(s, t["to"]))
    box += [{"type": "cut", "code": e["code"], "name": e.get("name"), "text": e["reason"]} for e in events if e["kind"] == "cut" and e.get("push", True)]


def queue_disclosures(state: dict, items: list[dict], stocks: list[dict], today: str) -> None:
    """減配・無配の適時開示を、ウォッチ銘柄と候補だけ、1回ずつ、outbox に足す"""
    target = {s["code"] for s in stocks if s.get("watch") or (s.get("signal") or {}).get("label") == "買い時"}
    day = date.fromisoformat(today)
    since, keep = (day - timedelta(days=DISCLOSURE_DAYS)).isoformat(), (day - timedelta(days=KEEP_SENT_DAYS)).isoformat()
    sent = {i: t for i, t in (state.get("sent") or {}).items() if t >= keep}
    for d in items:
        if d["kind"] == "down" and d["code"] in target and d["t"][:10] >= since and d["id"] not in sent:
            state.setdefault("outbox", []).append({"type": "cut", "code": d["code"], "name": d["name"], "text": f"開示: {d['title']}", "url": d.get("url")})
            sent[d["id"]] = d["t"][:10]
    state["sent"] = sent


def _line(i: dict, site: str) -> str:
    link = f"\n<{site}#{i['code']}>" if site else ""
    head = f"**{i.get('name') or ''}({i['code']})**"
    if i["type"] == "cut":
        src = f"\n<{i['url']}>" if i.get("url") else ""
        return f"{head}\n{i['text']}{src}{link}"
    f = lambda v, form: None if v is None else form.format(v)    # noqa: E731
    facts = [f(i.get("price"), "株価 {:,.0f}円"), f(i.get("yield"), "利回り {:.2f}%"), f(i.get("est_yield"), "会社予想の利回り {:.2f}%")]
    safety = [f(i.get("nocut"), "非減配{}年"), f(i.get("payout"), "配当性向{:.0f}%"), f(i.get("risk"), "減配リスク{}")]
    out = [f"{head} {i['tier']}", " / ".join(x for x in facts if x), "・".join(x for x in safety if x)]
    if (i.get("ni_yoy") or 0) < 0:
        out.append(f"注意: 直近四半期の純利益は前年比{i['ni_yoy']:.0f}%")
    return "\n".join(x for x in out if x) + link


def chunks(items: list[dict], site: str) -> list[tuple[str, list[dict]]]:
    """[(1通の本文, その中の通知)]。減配を先に。1通が上限を超えないように分ける"""
    out: list[tuple[str, list[dict]]] = []
    for kind, title in (("cut", "減配・無配の知らせ"), ("buy", "買い時の知らせ(終値で2営業日続けて条件を満たした銘柄)")):
        body, group = f"## {title}", []
        for i in (x for x in items if x["type"] == kind):
            line = _line(i, site)[:LIMIT - 200]
            if group and len(body) + len(line) + 2 > LIMIT:
                out.append((body, group))
                body, group = f"## {title}(続き)", []
            body, group = f"{body}\n\n{line}", group + [i]
        if group:
            out.append((body, group))
    return out


def post_discord(url: str, body: dict) -> None:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "jp-dividend-screener/1.0"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20):
                return
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 2:
                raise
            try:
                wait = float(e.headers.get("Retry-After") or 5)
            except ValueError:
                wait = 5.0
            time.sleep(min(wait, 30))


def _deliver(url: str, content: str, post) -> bool:
    try:
        post(url, {"content": content, "allowed_mentions": {"parse": []}})
        return True
    except Exception as e:   # noqa: BLE001 — 通知の失敗で、更新・公開を止めない。例外の文には、URLが入ることがあるので、種類だけを出す
        print(f"::warning::Discord に送れませんでした({type(e).__name__}{f' {e.code}' if isinstance(e, urllib.error.HTTPError) else ''})")
        return False


def send(path, url: str, site: str, post=post_discord) -> int:
    """outbox を送り、送れた分を消す。戻り値は、送れた件数。送り先が未設定なら、溜めずに捨てる(あとで設定したときに、古い知らせが、まとめて届かないように)"""
    state = load(path)
    box = state.get("outbox") or []
    if not box:
        print("NOTIFY: 知らせるものは、ありません")
        return 0
    if not url:
        print(f"NOTIFY: 送り先(DISCORD_WEBHOOK_URL)が未設定なので、{len(box)}件を送りません")
        save(path, {**state, "outbox": []})
        return 0
    if not HOOK.fullmatch(url):
        print("::warning::DISCORD_WEBHOOK_URL が、Discord のウェブフックのURLではありません")
        return 0
    n = 0
    for content, group in chunks(box, site):
        if not _deliver(url, content, post):
            break
        n += len(group)
        done = {id(g) for g in group}
        box = [i for i in box if id(i) not in done]
        save(path, {**state, "outbox": box})      # 途中で失敗しても、送れた分は、二度送らない
    print(f"NOTIFY: {n}件を送りました(残り {len(box)}件)")
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="届くかを確かめる1通を送る(outbox は変えない)")
    a = ap.parse_args()
    url, site = os.environ.get("DISCORD_WEBHOOK_URL", "").strip(), os.environ.get("SITE_URL", "").strip()
    if a.test:
        if not HOOK.fullmatch(url):
            print("::error::DISCORD_WEBHOOK_URL が未設定か、Discord のウェブフックのURLではありません")
            return 1
        return 0 if _deliver(url, "高配当株アプリからのテスト通知です。このチャンネルに、買い時と減配の知らせが届きます。", post_discord) else 1
    send(config.NOTIFY_STATE_PATH, url, site)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
