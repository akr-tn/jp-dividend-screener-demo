"""データの質: 「この銘柄の数字は、どれくらい信用できるか」を、銘柄ごとに出す。
取れていない項目・配当の履歴の短さ・特別配当らしい年・Yahooの値とのずれ・古さを、決まったルールで見つけ、
良好 / 注意 / 不足 の3段階にする。判定(買い時の点数・減配リスク)には使わない。数字を読むときの、注意書き。"""
from __future__ import annotations

from datetime import date

LEVELS = ("良好", "注意", "不足")

# 取れていないと、判定の根拠が減る項目(キー, 表示名, 金融は対象外か)
CORE = (("per", "PER", False), ("pbr", "PBR", False), ("roe", "ROE", False), ("equity_ratio", "自己資本比率", False),
        ("payout", "配当性向", False), ("eps", "EPS", False), ("revenue_growth", "売上成長", False),
        ("quarter_yoy", "四半期の前年比", False), ("fcf", "フリーCF", True), ("cash_div_cover", "営業CFの配当カバー", True))
SPIKE = 1.4            # 前後どちらの年よりも、この倍率より大きい年は、特別配当・記念配当の可能性
STALE_FIN_MONTHS = 15  # 最新の決算期が、これより古ければ「決算データが止まっている」
STALE_PRICE_DAYS = 6   # 株価の日付が、これより古ければ警告(連休をまたいでも、収まる日数)
DRIFT = 0.25           # 直近12か月の配当が、Yahooの値と、これ以上ずれたら警告


def _it(iid: str, text: str, sev: str) -> dict:
    return {"id": iid, "text": text, "sev": sev}     # sev: "warn"(注意) / "info"(知っておくとよいこと)


def _months_between(a: str, b: date) -> int | None:
    try:
        y, mo = int(a[:4]), int(a[5:7])
    except (TypeError, ValueError):
        return None
    return (b.year - y) * 12 + (b.month - mo)


def spikes(annual: dict) -> list[tuple[int, float]]:
    """前後の年のどちらよりも、SPIKE倍より大きい年(特別配当・記念配当の可能性)。[(年, 前後の大きい方に対する倍率)]"""
    out = []
    for y, v in annual.items():
        a, b = annual.get(y - 1), annual.get(y + 1)
        if not (v and a and b and a > 0 and b > 0):
            continue
        r = v / max(a, b)
        if r > SPIKE:
            out.append((y, r))
    return out


def data_quality(m: dict, annual: dict, check: dict | None, more: dict | None, today: date, fixes: list | None = None) -> dict:
    """{level, warns, missing, items:[{id,text,sev}]}"""
    fin = bool(m.get("is_financial"))
    items: list[dict] = []

    # 1. 取れていない項目(赤字でPERがないのは、データの欠けではないので数えない)
    loss = bool(m.get("latest_loss"))
    miss = [name for key, name, fin_skip in CORE
            if not (fin_skip and fin) and m.get(key) is None and not (key == "per" and loss) and not (key == "eps" and loss)]
    if miss:
        items.append(_it("missing", f"取れていない項目: {'・'.join(miss)}(このぶん、判定の根拠が減ります)", "warn" if len(miss) >= 3 else "info"))

    # 2. 配当の履歴
    yrs = m.get("annual_years") or 0
    if yrs < 5:
        items.append(_it("short_hist", f"配当の履歴が{yrs}年分しかありません(連続増配・非減配の年数は、これより長い可能性があります)", "warn"))
    elif yrs < 10:
        items.append(_it("short_hist", f"配当の履歴が{yrs}年分です(連続増配・非減配の年数は、取れた範囲で数えています)", "info"))
    chk = check or {}
    for s in chk.get("skipped") or []:
        items.append(_it("skipped", f"{s.get('year')}年は、配当の回数が通常と違う({s.get('kind')})ため、補正して数えています", "info"))
    if chk.get("dropped"):
        items.append(_it("dropped", f"{chk['dropped']}年は、期の一部しか取れていないため、数えていません", "info"))
    if chk.get("note"):
        items.append(_it("note", str(chk["note"]), "info"))

    # 3. 特別配当・記念配当らしい年。直近の「減配」が、その翌年なら、非減配の年数が、そこで切れている(警告)。古い年なら、いまの年数には響かない(参考)
    ann = annual or {}
    cuts = [t for t in ann if ann.get(t - 1) and ann[t] < ann[t - 1]]
    last_cut = max(cuts) if cuts else None
    for y, r in spikes(ann):
        if y + 1 == last_cut:
            items.append(_it("spike", f"{y}年の配当が、前後の年の約{r:.1f}倍(特別配当・記念配当の可能性)。翌年が減配に数えられ、非減配の年数が、そこで切れています", "warn"))
        elif y + 1 in cuts:
            items.append(_it("spike_old", f"{y}年の配当が、前後の年の約{r:.1f}倍(特別配当・記念配当の可能性)。翌年は減配に数えていますが、いまの年数には響きません", "info"))

    # 3.5 株式分割と同じ日の配当を、分割後の額に直した(Yahooが直さないことがある。pipeline/dividends.py の fix_split_day)
    for d, a, b, r in (fixes or []):
        items.append(_it("split_div", f"{d}は、株式分割(×{r:g})と同じ日の配当で、Yahooの値({a:g}円)は分割前の額のため、分割後の額({b:g}円)に直しています。会社予想の配当(Yahooの値)は、この間は使いません", "info"))

    # 4. 数字のずれ
    po = m.get("payout")
    if po is not None and po > 300:
        items.append(_it("payout", f"配当性向が{po:.0f}%(一時的な損失か、株式分割による、EPSのずれの可能性)", "warn"))
    v = ((more or {}).get("v") or {})
    yh, ours = v.get("ttm_dividend_yahoo"), m.get("ttm_dividend")
    if yh and ours and yh > 0 and ours > 0 and abs(ours / yh - 1) > DRIFT:
        items.append(_it("drift", f"直近12か月の配当が、Yahooの値とずれています(このアプリ {ours:g}円 / Yahoo {yh:g}円)", "warn"))

    # 5. 古さ
    pd = m.get("price_date")
    if pd:
        try:
            days = (today - date.fromisoformat(pd)).days
        except ValueError:
            days = 0
        if days > STALE_PRICE_DAYS:
            items.append(_it("stale_price", f"株価の日付が{pd}で、{days}日前のままです(取引停止か、取得の失敗の可能性)", "warn"))
    fe = m.get("financial_end")
    mo = _months_between(fe, today) if fe else None
    if mo is not None and mo > STALE_FIN_MONTHS:
        items.append(_it("stale_fin", f"最新の決算期が{fe[:7]}で、{mo}か月前のままです(決算データが止まっている可能性)", "warn"))

    warns = sum(1 for i in items if i["sev"] == "warn")
    short = yrs < 3 or len(miss) >= 5 or any(i["id"] == "stale_fin" for i in items)
    level = "不足" if short else "注意" if warns else "良好"
    return {"level": level, "warns": warns, "missing": len(miss), "items": items}
