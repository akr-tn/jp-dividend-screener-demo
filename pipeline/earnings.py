"""直近の決算(決算短信の Summary の XBRL)から、業績の実績・会社の通期予想・予想の修正を読み、機械的な評価を付ける。

取得は forecast.py が、配当予想と同じ zip から行う(二度ダウンロードしない)。ここは、解析と評価だけ。
項目名は、TDnet の決算短信のタクソノミ(tse-ed-t)。日本基準・IFRS・米国基準・銀行・保険で、名前が違う。"""
from __future__ import annotations

import re
import unicodedata

# 指標ごとの項目名(先にあるものを使う)
CONCEPTS = {
    "sales": ("NetSales", "NetSalesIFRS", "RevenueIFRS", "Revenue", "Revenue2", "NetSalesUS", "OperatingRevenues", "OperatingRevenuesIFRS",
              "OperatingRevenuesUS", "NetSalesAndOperatingRevenues", "NetSalesAndOperatingRevenuesUS", "GrossOperatingRevenues",
              "OrdinaryRevenuesBK", "OrdinaryRevenuesBKIFRS", "OrdinaryRevenuesIN", "OperatingRevenuesSE", "NetSalesOfCompletedConstructionContracts",
              "OperatingRevenuesSpecific", "TotalRevenuesUS", "RevenuesUS"),
    "op": ("OperatingIncome", "OperatingIncomeIFRS", "OperatingIncomeUS"),
    "ord": ("OrdinaryIncome", "ProfitBeforeTaxIFRS", "IncomeBeforeIncomeTaxesUS"),
    "net": ("ProfitAttributableToOwnersOfParent", "ProfitAttributableToOwnersOfParentIFRS", "NetIncome", "NetIncomeUS"),
}
# 修正・進捗・評価に使う利益(先にあるもの)。銀行・保険は営業利益がないので経常利益
MAIN = (("op", "営業利益"), ("ord", "経常利益"), ("net", "純利益"))

_CTX = re.compile(r"^(Current|Next|Prior)(YearDuration|AccumulatedQ[123]Duration)(?:_(ConsolidatedMember|NonConsolidatedMember))?"
                  r"_(Result|Forecast)Member$")


def facts(htm: str) -> dict:
    """{(項目名, 今期/来期/前期, 期間, 実績/予想): 値}。金額は円、増減率は %(scale=-2 の表示値)。連結を優先する"""
    out, solo = {}, {}
    for m in re.finditer(r"<ix:nonFraction\b([^>]*?)(/?)>", htm):
        if m.group(2) == "/":
            continue
        attrs = dict(re.findall(r'([\w:.-]+)="([^"]*)"', m.group(1)))
        name = attrs.get("name", "").split(":")[-1]
        c = _CTX.match(attrs.get("contextRef", ""))
        end = htm.find("</ix:nonFraction>", m.end())
        if not c or end < 0 or not attrs.get("scale"):
            continue
        text = re.sub(r"<[^>]+>", "", htm[m.end():end]).replace("&#160;", "").replace(",", "").strip()
        try:
            v = float(text) * (-1 if attrs.get("sign") == "-" else 1)
            if not name.startswith("ChangeIn"):
                v *= 10 ** int(attrs["scale"])
        except ValueError:
            continue
        key = (name, c.group(1), c.group(2), c.group(4))
        (solo if c.group(3) == "NonConsolidatedMember" else out).setdefault(key, v)
    return {**solo, **out}


def quarter_of(title: str) -> int:
    """件名 → 1〜3(四半期・中間)か 4(通期)"""
    t = unicodedata.normalize("NFKC", title or "")
    if "中間" in t:
        return 2
    m = re.search(r"第\s*([123])\s*四半期", t)
    return int(m.group(1)) if m else 4


def _figure(f: dict, key: str, which: str, period: str, kind: str):
    for concept in CONCEPTS[key]:
        v = f.get((concept, which, period, kind))
        if v is None:
            continue
        yoy = f.get(("ChangeIn" + concept, which, period, kind))
        prior = f.get((concept, "Prior", period, "Result")) if kind == "Result" else None
        turn = None
        if prior is not None and prior <= 0 < v:
            turn = "黒字転換"
        elif prior is not None and v < 0 <= prior:
            turn = "赤字転落"
        if yoy is None and prior is not None and prior > 0:
            yoy = round((v / prior - 1) * 100, 1)
        out = {"v": v, "yoy": yoy}
        if turn:
            out["turn"] = turn
        return out
    return None


def _block(f: dict, which: str, period: str, kind: str) -> dict:
    got = {k: _figure(f, k, which, period, kind) for k in CONCEPTS}
    return {k: v for k, v in got.items() if v}


def parse(htm: str, title: str, fy, t: str, doc_id: str, dividends: dict | None = None):
    """決算短信 → 記録。fy は (決算期の末日がある年, 決算月)、dividends は forecast.parse の結果。業績の実績がなければ None"""
    if not fy:
        return None
    f = facts(htm)
    q = quarter_of(title)
    result = _block(f, "Current", "YearDuration" if q == 4 else f"AccumulatedQ{q}Duration", "Result")
    if not result:
        return None
    ahead = fy[0] + 1 if q == 4 else fy[0]
    plan = _block(f, "Next" if q == 4 else "Current", "YearDuration", "Forecast")
    rec = {"t": t[:10], "id": doc_id, "doc": unicodedata.normalize("NFKC", title)[:40], "fy": fy[0], "fm": fy[1], "q": q, "result": result}
    if plan:
        rec["plan"] = {"fy": ahead, **plan}
    d = (dividends or {}).get(str(ahead))
    if d:
        rec["div"] = {"fy": ahead, "annual": d["annual"]}
    return rec


def main_key(block: dict):
    return next(((k, label) for k, label in MAIN if k in block), None)


def _revision(old: dict, new: dict) -> list:
    """同じ決算期の予想が、前の短信から変わった分。分割などで大きく動いた配当は、数えない"""
    out = []
    a, b = old.get("plan"), new.get("plan")
    if a and b and a["fy"] == b["fy"]:
        key = main_key(b)
        if key and key[0] in a and a[key[0]]["v"] != b[key[0]]["v"]:
            out.append({"label": f"{key[1]}の通期予想", "up": b[key[0]]["v"] > a[key[0]]["v"], "from": a[key[0]]["v"], "to": b[key[0]]["v"], "unit": "yen"})
    a, b = old.get("div"), new.get("div")
    if a and b and a["fy"] == b["fy"] and a["annual"] and b["annual"] != a["annual"] and 0.6 <= b["annual"] / a["annual"] <= 1.8:
        out.append({"label": "年間配当の予想", "up": b["annual"] > a["annual"], "from": a["annual"], "to": b["annual"], "unit": "dps"})
    return out


def merge(old: dict | None, new: dict) -> dict:
    """銘柄ごとに、いちばん新しい短信だけを残す。前の記録との予想の違いは revisions に残す(古い順に読む前提)"""
    if not old:
        return new
    if (new["t"], new["id"]) <= (old["t"], old["id"]):
        return old
    rev = _revision(old, new)
    return {**new, "revisions": rev} if rev else new


def evaluate(rec: dict | None):
    """記録 → 表示用(評価と理由を足す)。順調・普通・注意。材料がなければ verdict は None"""
    if not rec:
        return None
    points, good, weak, strong = [], 0, 0, 0

    def add(mark, text, heavy=False):
        nonlocal good, weak, strong
        points.append({"ok": mark, "text": text})
        if mark is True:
            good += 1
        elif mark is False:
            strong, weak = strong + heavy, weak + (not heavy)

    res, plan, q = rec["result"], rec.get("plan") or {}, rec["q"]
    key = main_key(res)
    if key:
        k, label = key
        cur, sales = res[k], res.get("sales") or {}
        if cur.get("turn"):
            add(cur["turn"] == "黒字転換", f"{label}が{cur['turn']}", heavy=True)
        elif cur["v"] < 0:      # 赤字は、前年比があっても「増益」と言わない(赤字が縮んだだけのことがある)
            add(False, f"{label}が赤字", heavy=True)
        elif cur.get("yoy") is not None:
            sy, py = sales.get("yoy"), cur["yoy"]
            head = f"{'増収' if sy > 0 else '減収' if sy < 0 else '売上横ばい'}{'増益' if py > 0 else '減益' if py < 0 else ''}・" if sy is not None else ""
            add(True if py > 0 else False if py < 0 else None, f"{head}{label}は前年比{py:+.1f}%", heavy=py <= -10)
    pk = main_key(plan)
    if pk:
        k, label = pk
        y = plan[k].get("yoy")
        if plan[k]["v"] < 0:
            add(False, f"会社の通期予想({plan['fy']}年{rec['fm']}月期)は、{label}が赤字", heavy=True)
        elif y is not None:
            add(True if y > 0 else False if y < 0 else None, f"会社の通期予想({plan['fy']}年{rec['fm']}月期)は、{label}が前年比{y:+.1f}%")
    progress = None
    if q < 4 and pk and pk[0] in res and plan[pk[0]]["v"] > 0:
        rate = round(res[pk[0]]["v"] / plan[pk[0]]["v"] * 100, 1)
        pace = q * 25
        progress = {"label": pk[1], "rate": rate, "pace": pace}
        add(True if rate >= pace else False if rate < pace - 10 else None,
            f"通期予想に対する{pk[1]}の進み具合は{rate:.0f}%(第{q}四半期の目安は{pace}%。季節で偏る会社もあります)")
    for r in rec.get("revisions") or []:
        fmt = (lambda v: f"{v:g}円") if r["unit"] == "dps" else (lambda v: f"{v / 1e8:,.0f}億円")
        add(r["up"], f"{r['label']}を{'上方' if r['up'] else '下方'}修正({fmt(r['from'])} → {fmt(r['to'])})", heavy=not r["up"])
    verdict = None if not points else "注意" if strong or weak >= 2 else "順調" if not weak and good >= 2 else "普通"
    return {**rec, "verdict": verdict, "points": points, "progress": progress}
