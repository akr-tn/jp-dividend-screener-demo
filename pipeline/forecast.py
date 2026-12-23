"""会社予想の配当(決算短信)。TDnet の決算短信の XBRL(Summary)から、1株あたり配当(DividendPerShare)の予想を読み、
public/data/dividend_forecast.json に残す。取得元は、TDnet の開示を公開している Yanoshin の WebAPI(無料・キー不要。disclosure.py と同じ)で、
一覧の url_xbrl(決算短信の XBRL のzip)から読む。対象は、このアプリにある銘柄だけ。
同じ zip から、直近の決算(業績の実績・通期予想)も読み、同じファイルの earnings に残す(解析は earnings.py)。

- 中間・四半期の決算短信には、**今期の通期の配当予想**(年間・期末)と、中間の実績が入っている。通期の決算短信には、**来期の配当予想**が入っている。
- TDnet のファイルは、約40日で消える(古い日は 404)。取れた分を、ファイルに溜めていく。取れなかった銘柄は、会社予想なしとして、今期の見込みは、推定(前年同時期の残り)のまま。
- 取れなくても、更新全体は止めない。同じ開示(id)は、二度読まない。"""
from __future__ import annotations

import io
import json
import re
import time
import unicodedata
import urllib.error
import urllib.request
import zipfile
from datetime import date, datetime, timedelta

from . import earnings
from .disclosure import API, LIMIT, UA, code4

LOOKBACK_DAYS = 7        # 毎回、さかのぼって見る日数(土日・取りこぼしを拾う)
BACKFILL_DAYS = 45       # ファイルがないとき(初回)に、さかのぼる日数。TDnet のファイルは約40日で消える
KEEP_SEEN_DAYS = 90      # 読み終えた開示の id を覚えておく日数(同じものを、二度読まないため)
PAUSE = 0.3              # zip を1件取るごとの休み(秒)。TDnet に負荷をかけない

_CTX = re.compile(r"^(Current|Next|Prior)YearDuration_(.+?)Member(?:_NonConsolidatedMember)?_(Result|Forecast|Lower|Upper)Member$")
_NUM = re.compile(r"^[0-9][0-9,]*(\.[0-9]+)?$")
_FY = re.compile(r"(\d{4})年\s*(\d{1,2})月期")


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "")


def fy_of_title(title: str):
    """件名 → (決算期の末日がある年, 決算月)。読めなければ None。「2027年3月期 第2四半期」→ (2027, 3)"""
    m = _FY.search(norm(title))
    return (int(m.group(1)), int(m.group(2))) if m else None


def is_tanshin(title: str) -> bool:
    """決算短信か(補足資料・REIT・訂正の見出しだけのものは除く)。訂正でも、数値の入った決算短信(Summary があるもの)は、読む"""
    t = norm(title)
    return "決算短信" in t and "補足" not in t and "REIT" not in t.upper() and "ＲＥＩＴ" not in title


def facts(htm: str) -> dict:
    """ixbrl(Summary)の、1株あたり配当(tse-ed-t:DividendPerShare)の、数値の事実。{(今期/来期/前期, 期間, 実績/予想/下限/上限): 円}。
    値の無いもの(空・「－」)や、自己閉じのタグは、入れない"""
    out = {}
    for m in re.finditer(r"<ix:nonFraction\b([^>]*?)(/?)>", htm):
        if m.group(2) == "/":
            continue
        attrs = dict(re.findall(r'([\w:.-]+)="([^"]*)"', m.group(1)))
        if not attrs.get("name", "").endswith(":DividendPerShare") or not attrs.get("scale"):
            continue
        c = _CTX.match(attrs.get("contextRef", ""))
        end = htm.find("</ix:nonFraction>", m.end())
        if not c or end < 0:
            continue
        text = re.sub(r"<[^>]+>", "", htm[m.end():end]).strip().replace("&#160;", "")
        if not _NUM.match(text):
            continue
        out[(c.group(1), c.group(2), c.group(3))] = float(text.replace(",", ""))
    return out


def _entry(f: dict, which: str, kinds: tuple, t: str, doc_id: str, title: str):
    """which(Current/Next)の、年間・期末・中間の配当予想(または実績)を、1つの記録にする。何も無ければ None。
    annual: 年間(年間の予想があればそれ。なければ 中間 + 期末)。interim: 中間(実績があれば実績、なければ予想)"""
    g = lambda per, kind: f.get((which, per, kind))   # noqa: E731
    annual = next((g("Annual", k) for k in kinds if g("Annual", k) is not None), None)
    year_end = next((g("YearEnd", k) for k in kinds if g("YearEnd", k) is not None), None)
    interim = next((g("SecondQuarter", k) for k in ("Result", "Forecast") if g("SecondQuarter", k) is not None), None)
    if annual is None and year_end is not None and interim is not None:
        annual = round(interim + year_end, 4)
    if annual is None:
        return None
    return {"annual": annual, "year_end": year_end, "interim": interim, "t": t[:10], "id": doc_id, "doc": norm(title)[:40]}


def parse(htm: str, title: str, t: str, doc_id: str) -> dict:
    """決算短信(ixbrl の Summary と件名) → {決算期のラベル(末日がある年): 記録}。今期の予想(または、通期なら実績)と、来期の予想"""
    fy = fy_of_title(title)
    if not fy:
        return {}
    f = facts(htm)
    out = {}
    cur = _entry(f, "Current", ("Forecast", "Result"), t, doc_id, title)
    if cur:
        out[str(fy[0])] = cur
    nxt = _entry(f, "Next", ("Forecast",), t, doc_id, title)
    if nxt:
        out[str(fy[0] + 1)] = nxt
    return out


def merge_entry(old: dict | None, new: dict) -> dict:
    """同じ銘柄・決算期の記録は、新しい発表を優先する(新しい方に年間がなく、古い方にあれば、古い方を残す。ない場合の取りこぼし対策)"""
    if not old:
        return new
    return new if (new["t"], new["id"]) >= (old["t"], old["id"]) else old


def summary_html(blob: bytes) -> str | None:
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except (zipfile.BadZipFile, ValueError):
        return None
    for n in z.namelist():
        if "Summary" in n and n.endswith((".htm", ".html")):
            return z.read(n).decode("utf-8", "ignore")
    return None


def _get(url: str, timeout: int = 60, tries: int = 2) -> bytes | None:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:   # 期限切れ。取り直しても無いので、待たない
                return None
            time.sleep(2 * (i + 1))
        except Exception:   # noqa: BLE001 — ネットワーク。次の試行へ、最後まで駄目なら None
            time.sleep(2 * (i + 1))
    return None


def fetch_list(day: date, timeout: int = 40, tries: int = 3):
    """1日分の、決算短信の開示(生の項目)。取れなかったときは None(「0件の日」と区別する)"""
    raw = _get(API.format(ymd=day.strftime("%Y%m%d"), limit=LIMIT), timeout=timeout, tries=tries)
    if raw is None:
        return None
    try:
        items = json.loads(raw.decode("utf-8")).get("items") or []
    except ValueError:
        return None
    return [d for d in ((it.get("Tdnet") or it) for it in items) if is_tanshin(d.get("title", "")) and d.get("url_xbrl")]


def load_raw(path) -> dict:
    try:
        d = json.loads(path.read_text())
        return {"items": d.get("items") or {}, "seen": d.get("seen") or {}, "earnings": d.get("earnings")}
    except (OSError, ValueError):
        return {"items": {}, "seen": {}, "earnings": None}


def load(path) -> dict:
    """{銘柄コード: {決算期のラベル: 記録}}。ファイルがなければ空"""
    return load_raw(path)["items"]


def load_earnings(path) -> dict:
    """{銘柄コード: 直近の決算の記録}。ファイルがなければ空"""
    return load_raw(path)["earnings"] or {}


def update(path, codes: set[str], today: date, get_list=None, get_zip=None, pause: float = PAUSE, notes: dict | None = None) -> dict:
    """dividend_forecast.json を更新して書く。戻り値は、ログ用の集計。notes を渡すと、普通配当・特別配当の内訳(breakdown.py)も読んで、銘柄ごとに入れる"""
    from . import breakdown
    cur = load_raw(path)
    items, seen = cur["items"], cur["seen"]
    # 決算の記録がまだないとき(ファイルがない・古い形)は、残っている分をさかのぼり、読み終えた開示も読み直す
    first = cur["earnings"] is None
    results = cur["earnings"] or {}
    get_list, get_zip = get_list or fetch_list, get_zip or _get
    days = BACKFILL_DAYS if first else LOOKBACK_DAYS
    ok = ng = read = nodata = fail = 0
    for k in reversed(range(days)):   # 古い順に読む(予想の修正を、前の短信と比べるため)
        day = today - timedelta(days=k)
        if day.weekday() >= 5:
            continue
        got = get_list(day)
        if got is None:
            ng += 1
            continue
        ok += 1
        for d in sorted(got, key=lambda d: (d.get("pubdate") or "", str(d.get("id")))):
            code, doc_id = code4(d.get("company_code", "")), str(d.get("id"))
            if code not in codes or (doc_id in seen and not first):
                continue
            blob = get_zip(d["url_xbrl"])
            time.sleep(pause)
            if blob is None:
                fail += 1       # 期限切れ・取れなかった(seen に入れない。次の回に、また試す。期限切れなら、また失敗するだけ)
                continue
            seen[doc_id] = (d.get("pubdate") or day.isoformat())[:10]
            htm = summary_html(blob)
            title, at = d.get("title", ""), d.get("pubdate") or day.isoformat()
            got_fy = parse(htm, title, at, doc_id) if htm else {}
            rec = earnings.parse(htm, title, fy_of_title(title), at, doc_id, got_fy) if htm else None
            if htm and notes is not None and (b := breakdown.from_summary(htm, title, at, doc_id, got_fy)):
                notes[code] = breakdown.merge(notes.get(code), b)
            if rec:
                results[code] = earnings.merge(results.get(code), rec)
            if not got_fy:
                nodata += 1
                continue
            read += 1
            for label, e in got_fy.items():
                items.setdefault(code, {})[label] = merge_entry(items.get(code, {}).get(label), e)
    if ok == 0:
        return {"ok": 0, "failed_days": ng, "read": 0, "written": False}
    keep_from = str(today.year - 1)
    for code in list(items):
        items[code] = {k: v for k, v in items[code].items() if k >= keep_from}
        if not items[code]:
            del items[code]
    old = (today - timedelta(days=400)).isoformat()
    results = {c: r for c, r in results.items() if r["t"] >= old}
    cut = (today - timedelta(days=KEEP_SEEN_DAYS)).isoformat()
    seen = {i: t for i, t in seen.items() if t >= cut}
    path.write_text(json.dumps({"fetched_at": datetime.now().strftime("%Y-%m-%dT%H:%M"), "items": items, "seen": seen, "earnings": results},
                               ensure_ascii=False, separators=(",", ":"), sort_keys=True))
    return {"ok": ok, "failed_days": ng, "read": read, "no_dividend_data": nodata, "download_failed": fail,
            "codes": len(items), "earnings": len(results), "written": True}
