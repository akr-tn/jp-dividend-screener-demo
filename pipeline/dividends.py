"""連続増配・非減配の数え方。

Yahooの配当は、権利落ち日ごとの1株配当(株式分割は調整済み)。これを決算期ごとに合計して、前の期と比べる。
そのまま比べると、次の場合に、実際と違う年数が出る。それぞれ、次のように扱う:

1. 決算期の変更(花王: 2012年に3月決算から12月決算へ。2012年は権利落ちが3回あり、合計が前後より大きい)
   特別配当・記念配当(1期だけ増えて、翌期に元へ戻る)
   → 前後の期より25%以上多く、翌期に元へ戻る期を「飛ばして」数える(前の期と、翌期を、直接くらべる)。
      見つけた期は、画面に出す(自動の補正は、疑いなので)。
2. 履歴の最初の期が、途中までの配当しか入っていない(履歴が切られている・Yahooの履歴の始まりが期の途中)
   → 最初の期は、増配・非減配の基準にしない(次の期が、増配に見えて、年数が1つ増えるのを避ける)。
3. 自動では直せない決算期の変更 → dividend_overrides.json に、銘柄ごとに書く(決算期の変更の日付と、変更前の決算月)。
   変更前は、その決算月の年度(2011年度 = 2011年4月〜2012年3月)で数える。変更後の最初の期(例: 9か月)は、1期として数える。

画面には、数えた範囲と、飛ばした期・補正を出す(dividend_check)。
"""
import calendar
import json
import math
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Optional

OVERRIDES_PATH = Path(__file__).resolve().parent.parent / "dividend_overrides.json"
SPIKE_RATIO = 1.25     # 前後の期より、これ以上多い期を、特別配当・決算期変更の疑いとする
NEIGHBOR_YEARS = 3     # 「ふつうの配当の回数」を見る、前後の期の数

KIND_COUNT = "回数が多い"   # 配当の回数が、前後の期より多い(決算期の変更・臨時の配当の疑い)
KIND_SPECIAL = "特別配当"   # 回数は同じで、金額だけ大きい(特別配当・記念配当の疑い)


def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def fix_split_day(divs, splits):
    """株式分割と同じ日の配当を、分割後の1株あたりの額に直す。(直した配当, [[日付, Yahooの値, 直した値, 分割の比率], ...])

    Yahooの配当は、分割より前の日付のものを、分割後の額に直してくれる(例: 3分割なら÷3)。ところが、分割と同じ日(権利落ち日が同じ)の配当は、
    直してくれず、分割前の額のまま入ることがある(例: 宝&CO 2026-11-27 は、会社の中間配当90円(分割前の額)が、そのまま90円。ほかの履歴は、分割後の額で20円など)。
    これを、そのまま使うと、直近12か月の配当・利回りが、2〜5倍に出てしまう。
    直し方: Yahooの値 a と、a÷比率 b のうち、**前後の配当(分割後の額)に近いほう**を選ぶ。近さは、前後の配当との比(対数)の絶対値の合計。
    b のほうが、はっきり近いとき(合計が a の0.8倍未満)だけ直す。同じくらいのとき(分割の前後で、配当が実際に大きく変わった可能性)は、直さない。
    前後の配当がなければ(比べられない)、直さない。Yahooが、あとで直したときは、a が前後に近いので、そのまま残る(二重に割らない)。
    splits は、[(日付, 比率)]。3分割は 3.0、株式併合(10株を1株)は 0.1。"""
    splits = {d: r for d, r in (splits or []) if r and r > 0 and abs(r - 1) > 1e-9}
    ds = sorted(divs)
    if not splits:
        return list(ds), []
    out, fixes, prev = [], [], None
    for i, (d, a) in enumerate(ds):
        r = splits.get(d[:10])
        if r and a > 0:
            nxt = next((x for _, x in ds[i + 1:] if x > 0), None)
            nb = [n for n in (prev, nxt) if n]
            if nb:
                b = a / r
                cost = lambda x: sum(abs(math.log(x / n)) for n in nb)   # noqa: E731
                if cost(b) < 0.8 * cost(a):
                    fixes.append([d[:10], round(a, 4), round(b, 4), r])
                    a = round(b, 4)
        out.append((d, a))
        if a > 0:
            prev = a
    return out, fixes


def load_overrides(path: Path = OVERRIDES_PATH) -> dict:
    """銘柄ごとの補正。{コード: {"note": ..., "fy_change": {...}}}。ファイルがなければ空。"_" で始まるキーは説明用なので読み飛ばす"""
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        return {}
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def _period(d: date, fy_month: int, change: Optional[dict]):
    """配当の権利落ち日 → (期のラベル, 期の末日)。ラベルは、期の末日がある年(決算期の変更前は、年度の開始年)"""
    if change:
        last_old, first_new = _d(change["last_old_fy_end"]), _d(change["first_new_fy_end"])
        old_m = int(change["old_fy_month"])
        if d <= last_old:    # 変更前: 旧決算月の年度(例: 2012年3月期 = 2011年度)
            y = d.year if d.month <= old_m else d.year + 1
            return y - 1, date(y, old_m, calendar.monthrange(y, old_m)[1])
        if d <= first_new:   # 変更後の最初の期(例: 2012年4〜12月の9か月)
            return first_new.year, first_new
    y = d.year if d.month <= fy_month else d.year + 1
    return y, date(y, fy_month, calendar.monthrange(y, fy_month)[1])


def periods(divs, today: date, fy_month: int = 12, change: Optional[dict] = None):
    """決算期ごとの配当の合計と回数。終わっていない期は除く。({ラベル: 合計}, {ラベル: 回数})"""
    total, count = {}, {}
    for ds, amt in divs:
        label, end = _period(_d(ds), fy_month, change)
        if end < today:
            total[label] = total.get(label, 0) + amt
            count[label] = count.get(label, 0) + 1
    ordered = sorted(total)
    return {y: round(total[y], 4) for y in ordered}, {y: count[y] for y in ordered}


def _typical_count(counts: dict, year: int) -> Optional[float]:
    near = [counts[y] for y in counts if y != year and abs(y - year) <= NEIGHBOR_YEARS]
    return median(near) if near else None


def find_skips(annual: dict, counts: dict) -> dict:
    """前後の期より25%以上多く、翌期に元へ戻る期。{ラベル: 種類}。年が飛んでいる所・最初と最後の期は、判断しない"""
    ys = sorted(annual)
    out = {}
    for i in range(1, len(ys) - 1):
        y, prev, nxt = ys[i], ys[i - 1], ys[i + 1]
        if y - prev != 1 or nxt - y != 1:
            continue
        p, c, n = annual[prev], annual[y], annual[nxt]
        if p > 0 and n > 0 and c >= p * SPIKE_RATIO and c >= n * SPIKE_RATIO:
            typical = _typical_count(counts, y)
            out[y] = KIND_COUNT if typical is not None and counts[y] > typical else KIND_SPECIAL
    return out


def drop_partial_oldest(annual: dict, counts: dict, truncated: bool) -> tuple:
    """いちばん古い期が、途中までの配当なら、除く。(残した期の配当, 除いた期のラベル or None)

    途中までとみなすのは、履歴が株価の取得期間で切られているとき、または、配当の回数が次の期たちより少ないとき。
    """
    ys = sorted(annual)
    if len(ys) < 2:
        return annual, None
    first = ys[0]
    typical = median(counts[y] for y in ys[1:1 + NEIGHBOR_YEARS])
    if truncated or counts[first] < typical:
        return {y: annual[y] for y in ys[1:]}, first
    return annual, None


def streaks(annual: dict, skip=frozenset()) -> tuple:
    """(連続増配年数, 非減配年数)。直近の確定期から遡る。skip の期は、ないものとして、前後の期を直接くらべる。"""
    ys = [y for y in sorted(annual) if y not in skip]

    def contiguous(a: int, b: int) -> bool:     # 年が連続しているか(間が、飛ばした期だけなら、連続とみなす)
        return all(y in skip for y in range(a + 1, b))

    inc = nocut = 0
    for i in range(len(ys) - 1, 0, -1):
        if not contiguous(ys[i - 1], ys[i]) or annual[ys[i]] <= annual[ys[i - 1]] * 1.0001:
            break
        inc += 1
    for i in range(len(ys) - 1, 0, -1):
        if not contiguous(ys[i - 1], ys[i]) or annual[ys[i]] < annual[ys[i - 1]] * 0.9999:
            break
        nocut += 1
    return inc, nocut


STALE_RATIO = 0.8


def recurring(annual: dict, ttm, forecast, cal, fy_month: int):
    """直近12か月の配当に、一度きりの配当(特別配当・記念配当)が混ざっていそうなときの、続くとみられる年間配当。なければ None。cal は metrics.div_cal

    例: ウェザーニューズ 2026年5月期の期末62.5円は、普通配当22.5円+40周年の記念配当40円。直近12か月は87.5円、今期の予想は50円。
    そのまま割ると、続かない利回りで「割安」に見えるので、続く額で計算する。
    続く額 = 今期の予想と、「直近12か月でいちばん少なかった1回分×年の回数」の、多い方。Yahooの予想は、これから行う株式分割の後の額のことがあり
    (安田倉庫 2026-12: 中間39円を払ったのに、予想は39円)、古いこともある。予想だけを信じない。
    直近12か月が、続く額より25%以上多く、続く額が、増える前の期の配当以上のときだけ(元の額より低いなら、特別配当ではなく、減配の疑い)。"""
    past = [annual[y] for y in sorted(annual)[-4:] if annual[y] > 0]
    paid = [a for _, a in cal or [] if a > 0]
    if not ttm or not forecast or not past or not paid:
        return None
    if len(paid) > 1:
        if max((a for mo, a in cal if mo != fy_month), default=0) >= forecast * STALE_RATIO:      # 期末より前の1回だけで、予想の年額に届きそう。予想が古いか、基準が違う
            return None
        forecast = max(forecast, min(paid) * (4 if len(paid) > 3 else 2))
    if ttm < forecast * SPIKE_RATIO or ttm < min(past) * SPIKE_RATIO or forecast < min(past[-2:]) * 0.999:
        return None
    return forecast


def total_extra(rec: dict, year: int) -> float:
    """内訳の記録(breakdown.py)の、決算期 year の、特別配当・記念配当の合計。年間の額が書いてあれば、それ"""
    p = (rec.get("extra") or {}).get(str(year)) or {}
    return p["y"] if "y" in p else round(sum(p.values()), 4)


def regular(annual: dict, ttm, forecast, cal, fy_month: int, rec: dict | None, fy: int | None) -> tuple:
    """続くとみられる年間配当。(額, 出どころ)。直近12か月のままでよければ (None, None)。rec は、決算短信の内訳(breakdown.py)、fy は今期

    出どころ: special = 短信で、特別配当・記念配当の額を確かめて除いた / count = 特別配当の記載はなく、支払いの回数や時期が変わって、直近12か月に1年分より多く入っている /
    lower = 特別配当の記載はなく、今期の会社予想が、前期より低い / guess = 短信の内訳がなく、配当の並びからの推定(recurring)"""
    if not rec or rec.get("fy") != fy or not ttm:
        g = recurring(annual, ttm, forecast, cal, fy_month)
        return (g, "guess") if g else (None, None)
    now, before = total_extra(rec, fy), total_extra(rec, fy - 1)
    plan, prev = rec.get("annual"), rec.get("prev")
    if prev and before and annual.get(fy - 1) and abs(annual[fy - 1] / (prev - before) - 1) <= 0.02:
        before = 0        # Yahoo の実績に、もともと特別配当が入っていない(川岸工業 2026年9月期)
    if now or before:
        base = plan - now if plan is not None else prev - before if prev and before and not rec.get("split") else None
        # 直近12か月の4分の1より少ない額は、株式分割などで、1株の基準が違う疑い
        return (round(base, 4), "special") if base and ttm / 4 <= base and ttm > base * 1.02 else (None, None)
    if not rec.get("split") and (plan is None or not rec.get("full")):       # 予想が未定か、前期の内訳をまだ読めていない。推定に頼る
        g = recurring(annual, ttm, forecast, cal, fy_month)
        return (g, "guess") if g else (None, None)
    if not plan or rec.get("split") or ttm < plan * 1.1 or ttm / 4 > plan:
        return None, None
    return plan, "count" if prev and plan >= prev * 0.98 else "lower"


def _years_ago(d: date, n: int = 1) -> date:
    """n年前の同じ月日(2月29日は、2月28日)"""
    try:
        return d.replace(year=d.year - n)
    except ValueError:
        return d.replace(year=d.year - n, day=28)


def fiscal_estimate(divs, today: date, fy_month: int = 12) -> Optional[dict]:
    """いまの決算期(まだ終わっていない期)の配当の見込み。{期, 期末, 確定分, 前年同時期の残り, 見込み, 回数...}。配当がなければ None。

    見込み = 今期に、すでに権利落ちした配当(確定分)+ 前の期の、いまから期末までの時期に出た配当(前年同時期の残り)。
    会社が発表した予想ではなく、去年と同じ時期に、同じ額が出るとした推定(増配や、特別配当の有無は、反映しない)。
    会社の予想を取れたら、「残り」をその予想に置き換える(別の機能)。"""
    label, end = _period(today, fy_month, None)
    start = _years_ago(end) + timedelta(days=1)
    got = [(ds, a) for ds, a in divs if start <= _d(ds) <= today]
    lo, hi = _years_ago(today), _years_ago(end)
    rest = [(ds, a) for ds, a in divs if lo < _d(ds) <= hi]
    confirmed, remaining = sum(a for _, a in got), sum(a for _, a in rest)
    if confirmed + remaining <= 0:
        return None
    return {"fy": label, "fy_end": end.isoformat(), "confirmed": round(confirmed, 4), "remaining": round(remaining, 4),
            "est": round(confirmed + remaining, 4), "n_confirmed": len(got), "n_remaining": len(rest)}


def analyze(divs, today: date, fy_month: int = 12, truncated: bool = False, override: Optional[dict] = None) -> dict:
    """配当の履歴 → 決算期ごとの配当・連続増配・非減配・数えた範囲と、補正の内容。"""
    override = override or {}
    annual, counts = periods(divs, today, fy_month, override.get("fy_change"))
    counted, dropped = drop_partial_oldest(annual, counts, truncated)
    skips = find_skips(counted, counts) if len(counted) >= 3 else {}
    inc, nocut = streaks(counted, skips)
    if skips and (inc, nocut) == streaks(counted):
        skips = {}      # 飛ばしても、年数が変わらないなら、補正していないのと同じ。画面には出さない
    elif skips:
        ys = sorted(y for y in counted if y not in skips)
        start = ys[max(0, len(ys) - 1 - max(inc, nocut))]       # 連続の始まり。これより前の疑いは、年数に関係しない
        skips = {y: k for y, k in skips.items() if y >= start}
    used = [y for y in sorted(counted) if y not in skips]
    return {
        "annual": annual, "inc": inc, "nocut": nocut,
        "check": {
            "from": used[0] if used else None, "to": used[-1] if used else None, "periods": len(used),
            "skipped": [{"year": y, "kind": k} for y, k in sorted(skips.items())],
            "dropped": dropped,
            "note": override.get("note"),
        },
    }
