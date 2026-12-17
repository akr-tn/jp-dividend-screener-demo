"""ライブ検証の記録: 毎日(取引日ごとに1回)、全銘柄の判定と、判定に使った指標を、そのまま貯める。

目的は2つ。
  1. 判定が、その後の値動き・減配と、結びついていたかを、実際の記録で測る(集計は livecheck.py)。
  2. 「どの指標・どのチェックが、あとから見て効いていたか」を、あとから調べられるようにする(ノウハウの蓄積)。
     そのため、総合点だけでなく、3つの点・8つの観点の点・ルールごとの点とOK/NG・警告・チェックリストの○×・主な指標の値を、すべて残す。

保存: data/live/<株価の日付>.json.gz を、1日1ファイル(追記のみ。過去のファイルは書き換えない)。3年分(KEEP_DAYS)を残し、古いものは消す。
画面で配るもの(public/)には、入れない(集計の live_check.json だけを配る)。1日に2回更新があっても、株価の日付が同じなら、2回目は記録しない。
"""
import gzip
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

KEEP_DAYS = 365 * 3
VERSION = 1

# 記録する主な指標(metrics のキー)。数値だけ。あとで足してもよい(各ファイルが、自分の項目の一覧を持つので、古いファイルも読める)
METRIC_KEYS = [
    "price", "yield", "ttm_dividend", "yield_avg", "yield_percentile", "yield_pct_3y", "yield_pct_5y", "yield_dev",
    "increase_years", "nocut_years", "dividend_cagr", "per", "pbr", "roe", "payout", "eps", "op_margin",
    "revenue_growth", "earnings_growth", "market_cap", "debt_to_equity", "current_ratio", "fcf", "fcf_coverage",
    "equity_ratio", "eps_cagr", "per_vs_self", "pbr_vs_self", "per_vs_sector", "pbr_vs_sector",
    "price_pos", "drawdown_3y", "rsi14", "ma200_dev", "pos52", "volatility", "beta", "avg_turnover",
    "price_chg_1y", "div_chg_fy", "fwd_yield", "fwd_dps", "buy_yield", "buy_price", "to_buy_pct", "high52", "low52",
]
GROUP_KEYS = ["value", "stability", "growth"]
CHECK_LEN = 10


def tier_of(s: dict) -> str:
    """q=厳選 / b=候補 / c=注目 / w=様子見 / x=見送り"""
    label = (s.get("signal") or {}).get("label")
    if label == "買い時":
        return "q" if s.get("quality") else "b"
    return {"検討": "c", "様子見": "w"}.get(label, "x")


# 大きい値は整数に、株価・1株の値は小数2桁、そのほか(率・倍率)は小数1桁に丸める(1日分のファイルを小さくするため。3年分で、約100MBを超えないように)
_INT_KEYS = {"market_cap", "avg_turnover", "fcf"}
_2DP_KEYS = {"price", "eps", "ttm_dividend", "fwd_dps", "buy_price", "high52", "low52"}


def _num(v, key: str = "") -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if key in _INT_KEYS:
        return int(round(v))
    return round(v, 2 if key in _2DP_KEYS else 1) if isinstance(v, float) else v


def latest_price_date(stocks: list[dict]) -> Optional[str]:
    ds = [(s.get("metrics") or {}).get("price_date") for s in stocks]
    ds = [d for d in ds if isinstance(d, str) and len(d) == 10]
    return max(ds) if ds else None


def build_record(day: str, stocks: list[dict], details: dict[str, dict], rule_ids: list[str], category_keys: list[str]) -> dict:
    """その日の記録。rows は {コード: [...]}。各項目の並びは、先頭の見出し(h・g・c・r・m)に書いてある。
    row = [区分, 総合点, 元の点, 優良, 信頼度(0〜1), 3つの点(g), 8観点の点(c), 警告(文), ルールごとの点(r), ルールごとのOK/NG(1/0/-), チェックの○×(10文字), チェックの数, 指標(m)]"""
    rows = {}
    for s in stocks:
        m = s.get("metrics") or {}
        sig = s.get("signal") or {}
        if not m.get("price") or not sig:
            continue
        groups = {g.get("key"): g.get("score") for g in sig.get("groups") or []}
        cats = {c.get("key"): c.get("score") for c in sig.get("categories") or []}
        reasons = {r.get("id"): r for r in (details.get(s["code"]) or {}).get("reasons") or [] if r.get("id")}
        rel = (sig.get("reliability") or {}).get("rate")
        cl = s.get("checklist")
        marks = None
        if cl:
            by_n = {c.get("n"): c.get("ok") for c in cl}
            marks = "".join("-" if by_n.get(i + 1) is None else ("1" if by_n[i + 1] else "0") for i in range(CHECK_LEN))
        rows[s["code"]] = [
            tier_of(s), sig.get("score"), sig.get("raw_score"), 1 if s.get("quality") else 0, round(rel, 2) if isinstance(rel, (int, float)) else None,
            [groups.get(k) for k in GROUP_KEYS], [cats.get(k) for k in category_keys],
            list(sig.get("warnings") or []),
            [round(reasons[i]["pts"], 1) if i in reasons else None for i in rule_ids],
            "".join("-" if i not in reasons else ("1" if reasons[i].get("ok") else "0") for i in rule_ids),
            marks, marks.count("1") if marks else None,
            [_num(m.get(k), k) for k in METRIC_KEYS],
        ]
    return {"v": VERSION, "d": day,
            "h": "区分,総合点,元の点,優良,信頼度,3つの点(g),8観点の点(c),警告,ルールごとの点(r),ルールごとのOK(r),チェックの○×,チェックの数,指標(m)",
            "g": GROUP_KEYS, "c": category_keys, "r": rule_ids, "m": METRIC_KEYS, "rows": rows}


def day_path(live_dir: Path, day: str) -> Path:
    return live_dir / f"{day}.json.gz"


def write_day(live_dir: Path, record: dict) -> bool:
    """その日のファイルが、まだなければ書く(書いたら True)"""
    live_dir.mkdir(parents=True, exist_ok=True)
    p = day_path(live_dir, record["d"])
    if p.exists():
        return False
    with gzip.open(p, "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump(record, f, ensure_ascii=False, separators=(",", ":"))
    return True


def prune(live_dir: Path, today: str, keep_days: int = KEEP_DAYS) -> int:
    """3年より古いファイルを消す。消した数を返す"""
    limit = (date.fromisoformat(today) - timedelta(days=keep_days)).isoformat()
    n = 0
    for p in live_dir.glob("*.json.gz"):
        if p.name[:10] < limit:
            p.unlink()
            n += 1
    return n


def list_days(live_dir: Path) -> list[str]:
    return sorted(p.name[:10] for p in live_dir.glob("*.json.gz")) if live_dir.exists() else []


def read_day(live_dir: Path, day: str) -> Optional[dict]:
    try:
        with gzip.open(day_path(live_dir, day), "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def summary(record: dict) -> dict[str, tuple]:
    """集計に使う項目だけ: {コード: (区分, 株価, 年間配当, 非減配の年数)}。ファイルごとの見出しで探すので、指標の一覧が変わっても読める"""
    keys = record.get("m") or []
    ix = {k: keys.index(k) if k in keys else None for k in ("price", "ttm_dividend", "nocut_years")}
    out = {}
    for code, row in (record.get("rows") or {}).items():
        mv = row[12] if len(row) > 12 else []
        g = lambda k: (mv[ix[k]] if ix[k] is not None and ix[k] < len(mv) else None)    # noqa: E731
        if g("price"):
            out[code] = (row[0], g("price"), g("ttm_dividend"), g("nocut_years"))
    return out
