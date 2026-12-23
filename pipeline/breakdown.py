"""配当の内訳(普通配当と、特別配当・記念配当)。決算短信の1ページ目の「配当の状況」の表と注記から読み、public/data/dividend_breakdown.json に残す。
直近12か月の配当に、一度きりの分がいくら入っているかを、推定ではなく、会社の発表で確かめるため(使うのは dividends.recurring)。

- 新しい決算短信は、forecast.py が毎日取る XBRL(Summary)から、一緒に読む(二度ダウンロードしない)。
- まだ記録のない銘柄は、開示の一覧(Yanoshin の WebAPI)で文書の番号を調べ、東証のサイトに残っているPDFから読む(TDnet のファイルは約40日で消えるため)。
  1回に BACKFILL 銘柄まで。直近12か月の配当が、予想より多い銘柄を先にする。
どちらも、登録のいらない公開資料。取れなくても、更新全体は止めない(記録がなければ、配当の並びからの推定を使う)。"""
from __future__ import annotations

import html
import io
import json
import re
import time
from datetime import date, timedelta

from . import earnings
from .forecast import _get, facts, fy_of_title, is_tanshin, norm

LIST_API = "https://webapi.yanoshin.jp/webapi/tdnet/list/{code}.json?limit=100"
PDF_URL = "https://www2.jpx.co.jp/disc/{code}0/{file}"
BACKFILL = 15            # 1回の更新で、PDFから読む銘柄の数
RETRY_DAYS = 30          # PDFから読めなかった銘柄を、もう一度試すまでの日数
MAX_AGE = 400            # これより古い短信は、使わない(日)
PAUSE = 0.3

_DASH = "-‐‑–—―－−"
_CELL = rf"(?:[\d,]+\.\d\d|[{_DASH}])"
_ROW = re.compile(rf"^[ ]*((?:\d ?){{1,4}})年 ?((?:\d ?){{1,2}})月 ?期 ?(\(予想\))?[ ]+({_CELL}(?:[ ]+{_CELL}){{0,4}})(?=\s|$)", re.M)
_TOKEN = re.compile(
    r"(?P<fy>(?:令和)?(\d{4}|\d{1,2})年\d{1,2}月期(?:\(予想\))?(?P<end>末)?)"
    r"|(?P<period>第1四半期末|第2四半期末|第3四半期末|中間(?!期)|期末|年間)"
    r"|(?P<extra>(?:特別|記念)配当)(?:金|額)?(?:として|は|が|を|:|、|・)?(?P<yen>\d[\d,]*(?:\.\d+)?)(?:円(?:(?P<sen>\d{1,2})銭)?|(?<=\.\d\d))"
    r"|(?P<plain>普通配当(?:金|額)?(?:として|は|が|を|:|、|・)?\d)"
    r"|(?P<stop>。|合計|の有無|\(注|※|配当の状況)")          # 表の見出し(第1四半期末…合計)や、前の文の時期を、持ち越さない
_OTHER_BASIS = re.compile(r"[^。]*(?:分割前基準|分割前の基準|分割を考慮しない|分割前に換算)[^。]*。?")      # 分割前の額に直した、参考の文
_PERIOD = {"第1四半期末": "q1", "第2四半期末": "q2", "中間": "q2", "第3四半期末": "q3", "期末": "q4", "年間": "y"}


def _year(s: str) -> int:
    y = int(s.replace(" ", ""))
    return y + 2018 if y < 100 else y        # 「9年3月期」は、令和9年


def notes(text: str) -> dict:
    """注記 → 特別配当・記念配当の額(1株あたり){決算期: {q1/q2/q3/q4/y: 円}}。
    文の中の決算期と時期(中間・期末…)を順に覚えておき、「特別配当40円」のような額が出たら、覚えている時期すべてに付ける。
    例: 「2025年3月期における第2四半期末配当金及び期末配当金には、それぞれ記念配当が5円含まれております」は、両方に5円。"""
    t = _OTHER_BASIS.sub("。", re.sub(r"\s+", "", norm(text)))
    out: dict = {}
    fy, targets, used, closed = None, [], False, False        # used: 特別・記念の額をもう付けた。closed: 次の時期が出たら、覚えた時期を捨てる
    for m in _TOKEN.finditer(t):
        if m["stop"]:
            targets, used, closed = [], False, False
        elif m["plain"]:
            closed = True
        elif m["fy"]:
            fy = _year(m[2])
            if closed:
                targets, used, closed = [], False, False
            if m["end"]:
                targets.append((fy, "q4"))
        elif m["period"]:
            if closed:
                targets, used, closed = [], False, False
            if fy and (fy, _PERIOD[m["period"]]) not in targets:
                targets.append((fy, _PERIOD[m["period"]]))
        elif targets:
            v = float(m["yen"].replace(",", "")) + int(m["sen"] or 0) / 100
            for y, p in targets:
                got = out.setdefault(str(y), {})
                got[p] = round(got.get(p, 0) + v, 4) if used else v        # 特別と記念の両方があるときは、足す
            used = closed = True
    return out


def total(parts: dict | None) -> float:
    """1つの決算期の、特別配当・記念配当の合計。年間の額が書いてあれば、それ"""
    p = parts or {}
    return p["y"] if "y" in p else round(sum(p.values()), 4)


def _num(s: str):
    return None if s in _DASH else float(s.replace(",", ""))


def table(text: str) -> dict | None:
    """「配当の状況」の表 → {fy: 予想の決算期, annual: 予想の年間, prev: その前の期の年間}。予想の行がなければ None。予想が未定・合計できないときは annual が None"""
    t = re.sub(r"月 ?期\s*\n\s*\(予想\)", "月期(予想)", norm(text))
    rows = [(_year(m[1]), bool(m[3]), [_num(c) for c in m[4].split()]) for m in _ROW.finditer(t)]
    i = next((k for k, r in enumerate(rows) if r[1]), None)
    if i is None:
        return None
    fy, cells = rows[i][0], rows[i][2]
    prev = next((r[2] for r in reversed(rows[:i]) if r[0] == fy - 1 and len(r[2]) == 5), None)
    return {"fy": fy, "annual": cells[-1], "prev": prev[4] if prev else None}


def _record(tb: dict, text: str, t: str, doc_id: str, title: str, url: str | None) -> dict:
    keep = {k: v for k, v in notes(text).items() if tb["fy"] - 1 <= int(k) <= tb["fy"]}
    return {**tb, "extra": keep, "split": "株式分割" in re.sub(r"\s+", "", norm(text)), "full": earnings.quarter_of(title) == 4,
            "t": t[:10], "id": doc_id, "doc": norm(title)[:40], "url": url}


def from_pdf_text(text: str, title: str, t: str, doc_id: str, url: str | None = None) -> dict | None:
    tb = table(text)
    return _record(tb, text, t, doc_id, title, url) if tb else None


def from_summary(htm: str, title: str, t: str, doc_id: str, dividends: dict) -> dict | None:
    """決算短信の XBRL(Summary)から。表の数字は、forecast.parse の結果(dividends)を使い、注記だけを文から読む"""
    fy = fy_of_title(title)
    if not fy:
        return None
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", htm, flags=re.S)))
    ahead = fy[0] + 1 if earnings.quarter_of(title) == 4 else fy[0]
    f = facts(htm)
    which = "Next" if ahead > fy[0] else "Current"
    annual = f.get((which, "Annual", "Forecast"))
    if annual is None and str(ahead) not in dividends and not notes(text):
        return None
    prev = f.get(("Current" if ahead > fy[0] else "Prior", "Annual", "Result"))
    return _record({"fy": ahead, "annual": annual, "prev": prev}, text, t, doc_id, title, None)


# full: 前の期の通期の短信(前期の内訳が書いてある)まで読んだか。読んでいて内訳がなければ、「特別配当の記載がない」と言える
def merge(old: dict | None, new: dict | None) -> dict | None:
    """新しい短信を優先する。前の短信にだけ書いてあった内訳は、引き継ぐ(四半期の短信では、注記が省かれることがあるため)"""
    if not old or not new:
        return new or old
    if (new["t"], new["id"]) < (old["t"], old["id"]):
        old, new = new, old
    return {**new, "full": new["full"] or (old["full"] and old["fy"] == new["fy"]), "prev": new["prev"] if new["prev"] is not None or old["fy"] != new["fy"] else old["prev"],
            "extra": {k: v for k, v in {**old["extra"], **new["extra"]}.items() if new["fy"] - 1 <= int(k) <= new["fy"]}}


# ------------------------------------------------------------ PDF(まだ記録のない銘柄)

def _pdf_text(blob: bytes) -> str:
    from pypdf import PdfReader
    return PdfReader(io.BytesIO(blob)).pages[0].extract_text() or ""


def read_docs(code: str, items: list[dict], today: date, get=_get, pdf_text=_pdf_text, pause: float = PAUSE) -> dict | None:
    """開示の一覧から、いちばん新しい決算短信と、直近の通期の決算短信(前期の内訳が書いてある)を選んで読む"""
    since = (today - timedelta(days=MAX_AGE)).isoformat()
    docs = sorted((d for d in items if is_tanshin(d.get("title", "")) and "訂正" not in norm(d["title"]) and (d.get("pubdate") or "") >= since),
                  key=lambda d: d["pubdate"], reverse=True)
    full = next((d for d in docs if earnings.quarter_of(d["title"]) == 4), None)
    rec = None
    for d in {id(x): x for x in [docs[0] if docs else None, full] if x}.values():
        file = (d.get("document_url") or "").rsplit("/", 1)[-1]
        url = PDF_URL.format(code=code, file=file)
        blob = get(url) if file.endswith(".pdf") else None
        time.sleep(pause)
        if blob:
            rec = merge(rec, from_pdf_text(pdf_text(blob), d["title"], d["pubdate"], str(d.get("id")), url))
    if rec and rec["t"] < docs[0]["pubdate"][:10]:       # いちばん新しい短信が読めなかった。前の短信の予想は、修正されているかもしれないので、使わない(前期の内訳だけを残す)
        rec = {**rec, "annual": None, "extra": {k: v for k, v in rec["extra"].items() if int(k) < rec["fy"]}}
    return rec


def read_pdfs(code: str, today: date) -> dict | None:
    raw = _get(LIST_API.format(code=code))
    return read_docs(code, [(i.get("Tdnet") or i) for i in json.loads(raw.decode("utf-8")).get("items") or []], today) if raw else None


def load_raw(path) -> dict:
    try:
        d = json.loads(path.read_text())
        return {"items": d.get("items") or {}, "tried": d.get("tried") or {}}
    except (OSError, ValueError):
        return {"items": {}, "tried": {}}


def load(path) -> dict:
    """{銘柄コード: 内訳の記録}。ファイルがなければ空"""
    return load_raw(path)["items"]


def update(path, found: dict, order: list[str], today: date, limit: int = BACKFILL, read=None) -> dict:
    """found(今回の XBRL から読んだ分)を足し、記録のない銘柄を、order の順に limit 銘柄まで PDF から読む。戻り値は、ログ用の集計"""
    read = read or read_pdfs        # 呼ぶときに決める(テストで差し替えられるように)
    cur = load_raw(path)
    items, tried = cur["items"], cur["tried"]
    for code, rec in found.items():
        items[code] = merge(items.get(code), rec)
    again = (today - timedelta(days=RETRY_DAYS)).isoformat()
    todo = [c for c in order if not items.get(c, {}).get("full") and tried.get(c, "") < again][:limit]
    got = 0
    for code in todo:
        try:
            rec = read(code, today)
        except Exception:   # noqa: BLE001 — 1銘柄の失敗で止めない
            rec = None
        if rec:
            items[code], got = merge(items.get(code), rec), got + 1
        if not (items.get(code) or {}).get("full"):
            tried[code] = today.isoformat()
    known = set(order)
    items = {c: r for c, r in items.items() if c in known}
    path.write_text(json.dumps({"items": items, "tried": {c: t for c, t in tried.items() if c in known}}, ensure_ascii=False, separators=(",", ":"), sort_keys=True))
    return {"from_xbrl": len(found), "pdf_tried": len(todo), "pdf_read": got, "codes": len(items)}
