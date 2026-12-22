"""ライブ検証の集計: 毎日の記録(livelog)から、判定が、その後の値動き・減配と、どう結びついたかを、月別に並べる。

見方:
  - 行 = 記録した月(その月に記録した、すべての日の平均)。列 = 30日後・60日後・…・360日後(30日ごと)。
  - 各日について、30×k日あとの記録(その日以降で、最も近い記録。取引のない日は、数日ずれる)と比べ、判定の区分(厳選・候補・…)ごとの平均を出す。
  - 値は5つ: 株価の変化 / 配当込みの変化(株価の変化 + 記録時点の年間配当÷株価 × 経過日数/365 の近似) / 全体の平均との差(ポイント) /
    減配の割合・増配の割合(直近12か月の配当額が、記録の日より、3%以上、減った・増えた銘柄の割合。特別配当や、支払い月のずれの影響を受ける)。
  - 毎日の記録は、ほぼ同じ銘柄が重なる。そのため、月の中の「日ごとの平均」を、さらに平均する(件数を、そのまま積み上げて、差が確かに見えるようにはしない)。
"""
from bisect import bisect_left
from datetime import date, timedelta
from pathlib import Path

from . import livelog

STEP = 30                   # 30日ごと
STEPS = 12                  # 30日後 〜 360日後
WINDOW = 5                  # 30日後の日に記録がなければ、その日から5日以内の、最も近い(後の)記録を使う
DIV_CHANGE = 3.0            # 直近12か月の配当額が、これ(%)以上、減った・増えた銘柄を、減配・増配と数える(支払い月のずれや、端数の誤差を、数えないため)
MAX_ABS_RETURN = 300.0      # 分割などで、株価の基準がずれた疑いのある値(±300%超)は、集計から外す
TIERS = ("q", "b", "c", "w", "x")      # 厳選 / 候補 / 注目 / 様子見 / 見送り
RISKS = ("rl", "rm", "rh")             # 減配リスク 低 / 中 / 高(判定の区分とは別の分け方。同じ銘柄が、両方に入る)
OUTLOOKS = ("gl", "gm", "gh")          # 増配の見込み 低 / 中 / 高(成長性のうち、配当の成長・連続増配・利益成長・EPS成長の点の帯。判定の区分とは別の分け方)
GROUPS = [("q", "厳選"), ("b", "候補"), ("qb", "候補以上"), ("c", "注目"), ("w", "様子見"), ("x", "見送り"), ("all", "全体"),
          ("rl", "減配リスク低"), ("rm", "減配リスク中"), ("rh", "減配リスク高"),
          ("gl", "増配の見込み低"), ("gm", "増配の見込み中"), ("gh", "増配の見込み高")]
MEMBERS = {"q": ("q",), "b": ("b",), "qb": ("q", "b"), "c": ("c",), "w": ("w",), "x": ("x",), "all": TIERS, "rl": ("rl",), "rm": ("rm",), "rh": ("rh",),
           "gl": ("gl",), "gm": ("gm",), "gh": ("gh",)}


def _day_cells(old: dict, new: dict, days: int, keys: tuple = TIERS) -> dict[str, tuple]:
    """1日分の記録 old と、days日あとの記録 new を比べ、区分ごとに (件数, 株価の変化の合計, 配当込みの合計, 減配の件数, 配当額を比べられた件数, 増配の件数) を返す(平均は、あとで出す)"""
    acc = {t: [0, 0.0, 0.0, 0, 0, 0] for t in keys}
    for code, (tier, p0, ttm0) in old.items():
        v = new.get(code)
        if not v or not v[1]:
            continue
        r = (v[1] / p0 - 1) * 100
        if abs(r) > MAX_ABS_RETURN:
            continue
        a = acc[tier]
        a[0] += 1
        a[1] += r
        a[2] += r + ((ttm0 / p0 * 100 * days / 365) if ttm0 else 0)
        if ttm0 and ttm0 > 0 and v[2] is not None:
            chg = (v[2] / ttm0 - 1) * 100
            a[4] += 1
            a[3] += 1 if chg <= -DIV_CHANGE else 0
            a[5] += 1 if chg >= DIV_CHANGE else 0
    return {t: tuple(a) for t, a in acc.items() if a[0]}


def _merge(cells: dict[str, tuple], members: tuple) -> tuple | None:
    n = sum(cells[t][0] for t in members if t in cells)
    if not n:
        return None
    ret = sum(cells[t][1] for t in members if t in cells) / n
    tot = sum(cells[t][2] for t in members if t in cells) / n
    nc = sum(cells[t][4] for t in members if t in cells)
    cut = sum(cells[t][3] for t in members if t in cells) / nc * 100 if nc else None
    inc = sum(cells[t][5] for t in members if t in cells) / nc * 100 if nc else None
    return n, ret, tot, cut, inc


def evaluate(live_dir: Path, today: str) -> dict:
    days = livelog.list_days(live_dir)
    recs, risks, outlooks = {}, {}, {}
    for d in days:
        r = livelog.read_day(live_dir, d)
        if r:
            recs[d] = livelog.summary(r)
            risks[d] = livelog.risk_keys(r)
            outlooks[d] = livelog.outlook_keys(r)
    dates = sorted(recs)
    ords = [date.fromisoformat(d).toordinal() for d in dates]
    # (月, 区分のグループ, k) → 日ごとの値の一覧
    acc: dict[tuple, list] = {}
    month_days: dict[str, int] = {}
    for i, d in enumerate(dates):
        month_days[d[:7]] = month_days.get(d[:7], 0) + 1
        for k in range(1, STEPS + 1):
            target = ords[i] + STEP * k
            j = bisect_left(ords, target)
            if j >= len(ords) or ords[j] - target > WINDOW:
                continue
            cells = _day_cells(recs[d], recs[dates[j]], ords[j] - ords[i])
            rold = {c: (risks[d][c], v[1], v[2]) for c, v in recs[d].items() if c in risks[d]}      # 減配リスクで分けたもの
            cells.update(_day_cells(rold, recs[dates[j]], ords[j] - ords[i], RISKS))
            gold = {c: (outlooks[d][c], v[1], v[2]) for c, v in recs[d].items() if c in outlooks[d]}      # 増配の見込みで分けたもの
            cells.update(_day_cells(gold, recs[dates[j]], ords[j] - ords[i], OUTLOOKS))
            allv = _merge(cells, MEMBERS["all"])
            if not allv:
                continue
            for key, _ in GROUPS:
                v = _merge(cells, MEMBERS[key])
                if v:
                    acc.setdefault((d[:7], key, k), []).append((v[0], v[1], v[2], v[1] - allv[1], v[3], v[4]))
    months = []
    for m in sorted(month_days):
        row = {}
        for key, _ in GROUPS:
            ks = []
            for k in range(1, STEPS + 1):
                xs = acc.get((m, key, k))
                if not xs:
                    ks.append(None)
                    continue
                cut = [x[4] for x in xs if x[4] is not None]
                inc = [x[5] for x in xs if x[5] is not None]
                ks.append([len(xs), sum(x[0] for x in xs),
                           round(sum(x[1] for x in xs) / len(xs), 2), round(sum(x[2] for x in xs) / len(xs), 2),
                           round(sum(x[3] for x in xs) / len(xs), 2),
                           round(sum(cut) / len(cut), 2) if cut else None, round(sum(inc) / len(inc), 2) if inc else None])
            row[key] = ks
        months.append({"m": m, "days": month_days[m], "cells": row})
    return {"as_of": today, "days": len(dates), "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
            "step": STEP, "steps": STEPS, "groups": [{"key": k, "name": n} for k, n in GROUPS],
            "cell": "[日数, 件数, 株価の変化%, 配当込み%, 全体との差pt, 減配の割合%, 増配の割合%]", "months": months}


def record_today(live_dir: Path, stocks: list[dict], details: dict[str, dict], today: str) -> bool:
    """今日(株価の日付)の記録をつくる。すでにあれば何もしない。3年より古いものは消す"""
    from .scoring import CATEGORY_LABELS, RULES
    day = livelog.latest_price_date(stocks)
    if not day:
        return False
    rec = livelog.build_record(day, stocks, details, [r.__name__ for r in RULES], list(CATEGORY_LABELS))
    wrote = livelog.write_day(live_dir, rec)
    livelog.prune(live_dir, today)
    return wrote
