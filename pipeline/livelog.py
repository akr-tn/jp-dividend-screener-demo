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
    "equity_ratio", "roa", "eps_cagr", "per_vs_self", "pbr_vs_self", "per_vs_sector", "pbr_vs_sector",
    "price_pos", "drawdown_3y", "rsi14", "ma200_dev", "pos52", "volatility", "beta", "avg_turnover",
    "price_chg_1y", "div_chg_fy", "fwd_yield", "fwd_dps", "buy_yield", "buy_price", "to_buy_pct", "high52", "low52",
    # 画面に出している、残りの数値の指標(将来、どの指標でも分析できるように、全部記録する)
    "annual_years", "eps_years", "yield_years", "per_hist_n", "pbr_hist_n", "per_median", "pbr_median",
    "w52_high", "w52_low", "w52_pos", "w52_from_high",
    # テクニカル(参考の表示。買い時の点数には入れていない。効くかを、あとで確かめるために記録する)
    "ma25_dev", "ma75_dev", "macd_pct", "macd_hist_pct", "macd_cross",
    # 同業比の、基準の中身(基準の値と、その会社数・銘柄数。出どころは、EXTRA_KEYS の *_sector_src)。東証の業種平均と、取得銘柄どうしの中央値の、効き方を比べるため
    "per_sector_base", "pbr_sector_base", "per_sector_n", "pbr_sector_n",
    # 決算期ベースの配当と利回り(前期の実績・今期の見込み(推定))。どの見方の利回りが、将来の減配・株価と合うかを、あとで比べるために記録する
    "fy_dividend", "fy_yield", "est_dividend", "est_yield",
]
# 区分けに使う(業種・市場・規模・景気区分・決算月・金融かどうか)。「景気敏感株には効くか」など、区分ごとに結果を比べるため
CTX_KEYS = ["sector", "market", "size", "style", "fy_month", "is_financial"]
# 判定の材料のうち、METRIC_KEYS に入っていないもの。配当の質(配当カバー・支払額・自社株買い・営業CF・総還元率)・会社の予想・業績の向き・
# FCFの内訳・市場の見方(アナリスト・機関投資家)・日付。詳細ファイルの extras と、metrics の辞書から取り出す(取得は、すでにしているので、追加のリクエストはない)
EXTRA_KEYS = [
    "cash_div_cover", "div_paid", "buyback", "op_cf", "total_return",
    "fwd_per", "fwd_eps", "fwd_diff",
    "fcf_cover_ratio", "fcf_cover_years", "fcf_negative_years",
    "rev_yoy", "op_yoy", "ni_yoy", "earnings_stable", "latest_loss",
    "target_mean", "target_gap", "target_n", "rec_key", "inst_pct",
    "ex_div_date", "next_earnings",
    "fwd_warn", "cf_year", "yield_avg5_yahoo",                        # 会社予想の警告(実績と大きく違う)・営業CFの決算年・Yahooの5年平均利回り
    "yield_cause", "drop_weak", "financial_end", "quarter_end", "dividend_last",   # 利回りの背景(増配・株価下落)・データの基準日
    "policy_type", "policy_target", "risk_count",                     # 配当方針の種類・目標(ウォッチ銘柄)・配当の兆しの警告の数
    "per_sector_src", "pbr_sector_src", "sector_base_month",   # 同業比の基準の出どころ(東証=業種の平均 / 同業=取得銘柄の中央値)と、東証の月
    "cut_risk_pts", "cut_risk_level", "cut_risk_ids",   # 減配リスクの点・低中高・当てはまった理由(コンマ区切り)。あとで、実際の減配と、突き合わせる
    "debt_status", "debt_amt", "cash_amt",   # 借金の状態(無借金・実質無借金・有借金。判定には、まだ使っていない)と、その材料。あとで、効くかを比べるため
]
GROUP_KEYS = ["value", "stability", "growth"]
CHECK_LEN = 10


def tier_of(s: dict) -> str:
    """q=厳選 / b=候補 / c=注目 / w=様子見 / x=見送り"""
    label = (s.get("signal") or {}).get("label")
    if label == "買い時":
        return "q" if s.get("quality") else "b"
    return {"検討": "c", "様子見": "w"}.get(label, "x")


# 大きい値は整数に、株価・1株の値は小数2桁、そのほか(率・倍率)は小数1桁に丸める(1日分のファイルを小さくするため。3年分で、約210MB。これ以上は増やさない)
_INT_KEYS = {"market_cap", "avg_turnover", "fcf", "op_cf", "div_paid", "buyback", "debt_amt", "cash_amt"}
_2DP_KEYS = {"price", "eps", "ttm_dividend", "fwd_dps", "buy_price", "high52", "low52", "fwd_eps", "target_mean"}


def _num(v, key: str = "") -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if key in _INT_KEYS:
        return int(round(v))
    return round(v, 2 if key in _2DP_KEYS else 1) if isinstance(v, float) else v


def _quarter_pct(m: dict, key: str) -> Optional[float]:
    """四半期の前年比(%)。赤字転落などで、率を出せない(pct が None)ときは None"""
    item = (((m.get("quarter_yoy") or {}).get("items") or {}).get(key) or {})
    return _num(item.get("pct"), "")


def extras_values(s: dict, extras: dict) -> list:
    """EXTRA_KEYS の並びで、値を返す。数値以外(推奨・日付)は、そのまま。真偽は 1/0"""
    m = s.get("metrics") or {}
    multi = m.get("fcf_cover_multi") or {}
    src = {
        "fcf_cover_ratio": multi.get("ratio"), "fcf_cover_years": multi.get("years"), "fcf_negative_years": multi.get("negative_years"),
        "rev_yoy": _quarter_pct(m, "revenue"), "op_yoy": _quarter_pct(m, "op_income"), "ni_yoy": _quarter_pct(m, "net_income"),
        "earnings_stable": m.get("earnings_stable"), "latest_loss": m.get("latest_loss"),
        "per_sector_src": m.get("per_sector_src"), "pbr_sector_src": m.get("pbr_sector_src"), "sector_base_month": m.get("sector_base_month"),
        "debt_status": m.get("debt_status"), "debt_amt": m.get("debt_amt"), "cash_amt": m.get("cash_amt"),
        "fwd_warn": m.get("fwd_warn"), "yield_cause": m.get("yield_cause"), "drop_weak": m.get("drop_weak"),
        "financial_end": m.get("financial_end"), "quarter_end": m.get("quarter_end"), "dividend_last": m.get("dividend_last"),
        "policy_type": s.get("policy_type"), "policy_target": s.get("policy_target"), "risk_count": len(m.get("risk_warnings") or []),
        "cut_risk_pts": (s.get("cut_risk") or {}).get("pts"), "cut_risk_level": (s.get("cut_risk") or {}).get("level"),
        "cut_risk_ids": ",".join(f.get("id", "") for f in (s.get("cut_risk") or {}).get("factors") or []) or None,
    }
    out = []
    for k in EXTRA_KEYS:
        v = src[k] if k in src else extras.get(k)
        if isinstance(v, bool):
            out.append(1 if v else 0)
        elif isinstance(v, str):
            out.append(v)
        else:
            out.append(_num(v, k))
    return out


def ctx_values(s: dict) -> list:
    m = s.get("metrics") or {}
    return [s.get("sector"), s.get("market"), s.get("size"), s.get("style"), m.get("fy_month"), 1 if m.get("is_financial") else 0]


def latest_price_date(stocks: list[dict]) -> Optional[str]:
    ds = [(s.get("metrics") or {}).get("price_date") for s in stocks]
    ds = [d for d in ds if isinstance(d, str) and len(d) == 10]
    return max(ds) if ds else None


def build_record(day: str, stocks: list[dict], details: dict[str, dict], rule_ids: list[str], category_keys: list[str]) -> dict:
    """その日の記録。rows は {コード: [...]}。各項目の並びは、先頭の見出し(h・g・c・r・m)に書いてある。
    row = [区分, 総合点, 元の点, 優良, 信頼度(0〜1), 3つの点(g), 8観点の点(c), 警告(文), ルールごとの点(r), ルールごとのOK/NG(1/0/-), チェックの○×(10文字), チェックの数, 指標(m), 区分け(ctx), 判定の材料(x)]
    チェックの達成率や、総合点(参考)(判定点×70% + チェック×30%)は、記録せず、あとから計算する(割合を変えて、計算し直せるように)。"""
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
            ctx_values(s), extras_values(s, (details.get(s["code"]) or {}).get("extras") or {}),
        ]
    return {"v": VERSION, "d": day,
            "h": "区分,総合点,元の点,優良,信頼度,3つの点(g),8観点の点(c),警告,ルールごとの点(r),ルールごとのOK(r),チェックの○×,チェックの数,指標(m),区分け(ctx),判定の材料(x)",
            "g": GROUP_KEYS, "c": category_keys, "r": rule_ids, "m": METRIC_KEYS, "ctx": CTX_KEYS, "x": EXTRA_KEYS, "rows": rows}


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


RISK_KEY = {"低": "rl", "中": "rm", "高": "rh"}      # 減配リスクの区分(livecheck の、区分とは別の分け方)


def risk_keys(record: dict) -> dict[str, str]:
    """{コード: rl / rm / rh}。減配リスクが判定できた銘柄だけ。ファイルごとの見出し(x)で探すので、この項目がない古いファイルは、空になる"""
    xs = record.get("x") or []
    if "cut_risk_level" not in xs:
        return {}
    i = xs.index("cut_risk_level")
    out = {}
    for code, row in (record.get("rows") or {}).items():
        ev = row[14] if len(row) > 14 else []
        k = RISK_KEY.get(ev[i]) if i < len(ev) else None
        if k:
            out[code] = k
    return out


OUTLOOK_KEY = ("gl", "gm", "gh")      # 増配の見込み 低 / 中 / 高(判定の区分とは別の分け方)


def outlook_keys(record: dict) -> dict[str, str]:
    """{コード: gl / gm / gh}。「増配の見込み」(成長性のうち、配当の成長・連続増配・利益成長・EPS成長)の点の帯。
    記録の「ルールごとの点」から、あとで計算する(帯の線を変えても、計算し直せるように)。使えた配点が少ない銘柄・この項目がない記録は、入らない"""
    from .scoring import OUTLOOK_BANDS, OUTLOOK_MIN_AVAILABLE, OUTLOOK_RULES, part_score
    ids = record.get("r") or []
    out = {}
    for code, row in (record.get("rows") or {}).items():
        pts = row[8] if len(row) > 8 and isinstance(row[8], list) else []
        by = {n: p for n, p in zip(ids, pts) if p is not None and n in OUTLOOK_RULES}
        score, avail = part_score(by, OUTLOOK_RULES)
        if score is None or avail < OUTLOOK_MIN_AVAILABLE:
            continue
        out[code] = OUTLOOK_KEY[0] if score < OUTLOOK_BANDS[0] else OUTLOOK_KEY[1] if score < OUTLOOK_BANDS[1] else OUTLOOK_KEY[2]
    return out


def summary(record: dict) -> dict[str, tuple]:
    """集計に使う項目だけ: {コード: (区分, 株価, 年間配当)}。ファイルごとの見出しで探すので、指標の一覧が変わっても読める"""
    keys = record.get("m") or []
    ix = {k: keys.index(k) if k in keys else None for k in ("price", "ttm_dividend")}
    out = {}
    for code, row in (record.get("rows") or {}).items():
        mv = row[12] if len(row) > 12 else []
        g = lambda k: (mv[ix[k]] if ix[k] is not None and ix[k] < len(mv) else None)    # noqa: E731
        if g("price"):
            out[code] = (row[0], g("price"), g("ttm_dividend"))
    return out
