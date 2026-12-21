"""配当の発表(適時開示)。東証の適時開示(TDnet)の、配当に関する開示を拾って、public/data/disclosures.json に残す。
取得元は、TDnet の開示を公開している Yanoshin の WebAPI(無料・キー不要)。件名だけを使い、本文は読まない。
対象は、このアプリにある銘柄だけ。取れなかった日があっても、前回の分は残す(更新自体は止めない)。"""
from __future__ import annotations

import json
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta

API = "https://webapi.yanoshin.jp/webapi/tdnet/list/{ymd}.json?limit={limit}"
LIMIT = 3000          # 1日の開示は、多い日で数百〜千件。余裕を見る
LOOKBACK_DAYS = 7     # 毎回、さかのぼって見る日数(土日・取りこぼしを拾う)
KEEP_DAYS = 60        # 残す日数
UA = "jp-dividend-screener (personal study)"

# 件名の分類。順番が優先順(先に当たったものが勝つ)
SKIP = ("受領", "基準日", "優待")          # 子会社からの配当金受領・基準日の案内・株主優待は、配当の判断に関係が薄い
DOWN = ("減配", "無配", "配当を行わない", "配当の中止", "配当を見送")
UP = ("増配", "復配", "記念配当", "特別配当", "普通配当の実施", "配当を実施")
KINDS = {"up": "増配", "down": "減配", "revise": "予想修正", "decide": "配当決定", "policy": "方針", "other": "配当"}


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "")


def classify(title: str) -> str | None:
    """件名から、配当の発表の種類を返す。配当に関係がなければ None"""
    t = norm(title)
    if not any(w in t for w in ("配当", "増配", "減配", "復配", "無配", "株主還元", "累進")):
        return None
    if any(w in t for w in SKIP):
        return None
    if any(w in t for w in DOWN):
        return "down"
    if any(w in t for w in UP):
        return "up"
    if "配当予想" in t or "配当の予想" in t:
        return "revise"
    if "剰余金の配当" in t or "配当に関する" in t:
        return "decide"
    if "方針" in t or "株主還元" in t or "累進" in t:
        return "policy"
    return "other"


def code4(c: str) -> str:
    """TDnet の会社コード(5桁。末尾は0)を、4桁の証券コードにする。英字入り(435A0)も同じ"""
    c = (c or "").strip().upper()
    return c[:4] if len(c) == 5 and c.endswith("0") else c


def parse(payload: dict, codes: set[str]) -> list[dict]:
    out = []
    for it in payload.get("items") or []:
        d = it.get("Tdnet") or it
        code = code4(d.get("company_code", ""))
        kind = classify(d.get("title", ""))
        if kind is None or code not in codes:
            continue
        out.append({"id": str(d.get("id")), "t": (d.get("pubdate") or "")[:16], "code": code,
                    "name": norm(d.get("company_name", "")), "title": norm(d.get("title", "")), "kind": kind,
                    "url": d.get("document_url") or None})
    return out


def fetch_day(day: date, codes: set[str], tries: int = 3, timeout: int = 40) -> list[dict] | None:
    """1日分を取る。取れなかった(ネットワーク・形式)ときは None(「開示が0件の日」と区別する)"""
    url = API.format(ymd=day.strftime("%Y%m%d"), limit=LIMIT)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return parse(json.loads(r.read().decode("utf-8")), codes)
        except Exception:   # noqa: BLE001 — どの失敗でも、次の試行へ。最後まで駄目なら None
            time.sleep(2 * (i + 1))
    return None


def merge(prev: list[dict], new: list[dict], today: date) -> list[dict]:
    """前回の分と新しい分を、id で重ねる(新しい方を優先)。古いものは捨て、新しい順に並べる"""
    by_id = {x["id"]: x for x in prev}
    by_id.update({x["id"]: x for x in new})
    cut = (today - timedelta(days=KEEP_DAYS)).isoformat()
    return sorted((x for x in by_id.values() if x["t"][:10] >= cut), key=lambda x: (x["t"], x["id"]), reverse=True)


def update(path, codes: set[str], today: date, fetch=None) -> dict:
    """disclosures.json を更新して書く。戻り値は、ログ用の集計"""
    try:
        prev = json.loads(path.read_text()).get("items") or []
    except (OSError, ValueError):
        prev = []
    fetch = fetch or fetch_day      # 呼ぶときに決める(テストで差し替えられるように)
    new, ok, ng = [], 0, 0
    for k in range(LOOKBACK_DAYS):
        day = today - timedelta(days=k)
        if day.weekday() >= 5:      # 土日は開示がない
            continue
        got = fetch(day, codes)
        if got is None:
            ng += 1
        else:
            ok += 1
            new += got
    if ok == 0:                      # 1日も取れなかったら、ファイルは触らない
        return {"ok": 0, "failed": ng, "new": 0, "total": len(prev), "written": False}
    items = merge(prev, new, today)
    path.write_text(json.dumps({"fetched_at": datetime.now().strftime("%Y-%m-%dT%H:%M"), "items": items},
                               ensure_ascii=False, separators=(",", ":")))
    return {"ok": ok, "failed": ng, "new": len(new), "total": len(items), "written": True}
