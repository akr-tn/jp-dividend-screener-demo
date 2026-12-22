import gzip
import json
from datetime import date, timedelta

from pipeline import config, livecheck, livelog
from pipeline.scoring import CATEGORY_LABELS, RULES

RULE_IDS = [r.__name__ for r in RULES]
CAT_KEYS = list(CATEGORY_LABELS)


def st(code, label="様子見", quality=False, price=100.0, ttm=3.0, nocut=5, checklist=None, **extra):
    return {"code": code, "quality": quality, "checklist": checklist, "sector": extra.get("sector", "銀行業"), "market": "プライム", "size": "大型", "style": "中間",
            "signal": {"label": label, "score": 60, "raw_score": 62, "warnings": ["w1"] if extra.get("warn") else [],
                       "groups": [{"key": "value", "score": 10}, {"key": "stability", "score": 20}, {"key": "growth", "score": 30}],
                       "categories": [{"key": "yield", "score": 7}], "reliability": {"rate": 0.95}},
            "metrics": {"price": price, "price_date": "2026-12-01", "ttm_dividend": ttm, "nocut_years": nocut, "yield": 3.0, "per": 12.34567, "fy_month": 3, "is_financial": False,
                        "earnings_stable": True, "latest_loss": False, "roa": 4.567, "debt_status": "実質無借金", "debt_amt": 1234567.8, "cash_amt": 2345678.9,
                        "fcf_cover_multi": {"ratio": 1.234, "years": 4, "negative_years": 1},
                        "quarter_yoy": {"items": {"revenue": {"pct": 5.123}, "op_income": {"pct": None, "kind": "赤字転落"}}}}}


def rec(day, stocks, details=None):
    return livelog.build_record(day, stocks, details or {}, RULE_IDS, CAT_KEYS)


def put(live_dir, day, stocks, details=None):
    r = rec(day, stocks, details)
    livelog.write_day(live_dir, r)


def test_tier_of_separates_selected_from_plain_buy():
    assert livelog.tier_of(st("1", "買い時", True)) == "q" and livelog.tier_of(st("1", "買い時")) == "b"
    assert [livelog.tier_of(st("1", l)) for l in ("検討", "様子見", "見送り")] == ["c", "w", "x"]


def test_record_keeps_scores_rules_checks_and_metrics():
    cl = [{"n": i + 1, "ok": (True if i % 3 == 0 else False if i % 3 == 1 else None)} for i in range(10)]
    details = {"1": {"reasons": [{"id": RULE_IDS[0], "ok": True, "pts": 12.5}, {"id": RULE_IDS[2], "ok": False, "pts": 0.0}]}}
    r = rec("2026-12-01", [st("1", checklist=cl, warn=True), st("2", price=None)], details)
    assert list(r["rows"]) == ["1"]                               # 株価のない銘柄は、記録しない
    row = r["rows"]["1"]
    assert row[0] == "w" and row[1] == 60 and row[2] == 62 and row[4] == 0.95
    assert row[5] == [10, 20, 30] and row[6][0] == 7 and row[6][1] is None
    assert row[7] == ["w1"]
    assert row[8][0] == 12.5 and row[8][1] is None and row[8][2] == 0.0
    assert row[9].startswith("1-0") and len(row[9]) == len(RULE_IDS)       # 1=OK, 0=NG, -=採点されず
    assert row[10] == "10-10-10-1" and row[11] == 4                         # チェックの○×(-は、判定できず)と、○の数
    assert row[12][r["m"].index("per")] == 12.3 and row[12][r["m"].index("price")] == 100.0


def test_record_keeps_context_and_extras():
    details = {"1": {"extras": {"cash_div_cover": 2.5, "buyback": 1234567.8, "fwd_per": 11.3071, "rec_key": "hold", "ex_div_date": "2027-03-30", "next_earnings": None}}}
    r = rec("2026-12-01", [st("1")], details)
    row = r["rows"]["1"]
    ctx = dict(zip(r["ctx"], row[13]))
    assert ctx == {"sector": "銀行業", "market": "プライム", "size": "大型", "style": "中間", "fy_month": 3, "is_financial": 0}
    x = dict(zip(r["x"], row[14]))
    assert x["cash_div_cover"] == 2.5 and x["buyback"] == 1234568 and x["fwd_per"] == 11.3 and x["rec_key"] == "hold" and x["ex_div_date"] == "2027-03-30"
    assert x["next_earnings"] is None and x["op_cf"] is None                       # 無いものは None
    assert (x["fcf_cover_ratio"], x["fcf_cover_years"], x["fcf_negative_years"]) == (1.2, 4, 1)     # FCFの辞書を、平らにする
    assert x["rev_yoy"] == 5.1 and x["op_yoy"] is None                              # 赤字転落などで、率が出ない四半期は None
    assert x["earnings_stable"] == 1 and x["latest_loss"] == 0                      # 真偽は 1/0
    assert x["debt_status"] == "実質無借金" and x["debt_amt"] == 1234568 and x["cash_amt"] == 2345679      # 借金の状態は文字のまま、金額は整数
    assert dict(zip(r["m"], row[12]))["roa"] == 4.6                                  # ROAは、数値の指標に入る
    assert len(row) == 15 and len(row[14]) == len(livelog.EXTRA_KEYS)


def test_write_day_is_append_only_prune_keeps_three_years(tmp_path):
    live = tmp_path / "live"
    assert livelog.write_day(live, rec("2026-12-01", [st("1")])) is True
    assert livelog.write_day(live, rec("2026-12-01", [st("1", price=999)])) is False      # 同じ日は、書き直さない
    assert livelog.read_day(live, "2026-12-01")["rows"]["1"][12][0] == 100.0
    for d in ("2020-01-01", "2024-01-01"):
        livelog.write_day(live, rec(d, [st("1")]))
    assert livelog.prune(live, "2026-12-17") == 1 and livelog.list_days(live) == ["2024-01-01", "2026-12-01"]
    assert livelog.read_day(live, "1999-01-01") is None


def test_latest_price_date():
    a, b = st("1"), st("2")
    b["metrics"]["price_date"] = "2026-12-03"
    assert livelog.latest_price_date([a, b]) == "2026-12-03" and livelog.latest_price_date([]) is None


def _history(tmp_path, base="2026-01-05", days=70):
    """毎日(土日も含めて)記録した、合成の履歴。1=厳選(上がる) 2=様子見(横ばい) 3=見送り(下がり、減配)"""
    live = tmp_path / "live"
    d0 = date.fromisoformat(base)
    for i in range(days):
        d = (d0 + timedelta(days=i)).isoformat()
        stocks = [st("1", "買い時", True, price=100 + i, ttm=4 if i < 40 else 5),          # 増配(4→5)
                  st("2", price=100.0, ttm=3),                                       # 据置
                  st("3", "見送り", price=100 - i * 0.5, ttm=3 if i < 40 else 2)]    # 減配(3→2)
        put(live, d, stocks)
    return live


def test_evaluate_monthly_cohorts_every_30_days(tmp_path):
    live = _history(tmp_path)
    r = livecheck.evaluate(live, "2026-03-16")
    assert r["days"] == 70 and r["first"] == "2026-01-05" and r["step"] == 30 and r["steps"] == 12
    jan = next(m for m in r["months"] if m["m"] == "2026-01")
    q30 = jan["cells"]["q"][0]                        # 厳選の、30日後
    nd, n, ret, tot, exc, cut, inc = q30
    assert nd >= 20 and n == nd and 20 < ret < 31                    # 30日後の株価の変化(+25%前後)
    assert tot > ret                                  # 配当込みは、配当の分だけ上
    assert exc > 0                                    # 全体の平均より上
    assert jan["cells"]["x"][0][2] < 0 and jan["cells"]["w"][0][2] == 0.0
    assert jan["cells"]["qb"][0][2] == jan["cells"]["q"][0][2]          # 候補以上 = 厳選 + 候補(候補はなし)
    assert jan["cells"]["q"][2] is None                                 # 90日後の記録は、まだない(履歴が70日分)
    x30, q30 = jan["cells"]["x"][0], jan["cells"]["q"][0]
    assert 0 < x30[5] < 100 and x30[6] == 0.0             # 見送り: 配当が3%以上減った日がある(減配)。増配はない
    assert q30[5] == 0.0 and 0 < q30[6] < 100              # 厳選: 減配はなく、配当が3%以上増えた日がある(増配)
    assert jan["cells"]["w"][0][5] == 0.0 and jan["cells"]["w"][0][6] == 0.0      # 様子見: 据置


def test_evaluate_uses_nearest_later_record_within_window_and_skips_gaps(tmp_path):
    live = tmp_path / "live"
    put(live, "2026-01-01", [st("1", price=100)])
    put(live, "2026-02-03", [st("1", price=110)])             # 30日後(1/31)から3日あと: 窓の中
    put(live, "2026-03-20", [st("1", price=500)])             # 60日後(3/2)から18日あと: 窓の外
    r = livecheck.evaluate(live, "2026-03-20")
    cells = next(m for m in r["months"] if m["m"] == "2026-01")["cells"]["all"]
    assert cells[0][2] == 10.0 and cells[1] is None
    assert livecheck.evaluate(tmp_path / "none", "2026-03-20")["months"] == []


def test_evaluate_ignores_split_like_jumps(tmp_path):
    live = tmp_path / "live"
    put(live, "2026-01-01", [st("1", price=100), st("2", price=100)])
    put(live, "2026-01-31", [st("1", price=1000), st("2", price=110)])        # 1銘柄は+900%(分割の疑い)
    c = livecheck.evaluate(live, "2026-02-01")["months"][0]["cells"]["all"][0]
    assert c[1] == 1 and c[2] == 10.0


def test_summary_reads_by_the_files_own_header(tmp_path):
    r = rec("2026-12-01", [st("1", nocut=7)])
    s = livelog.summary(r)
    assert s["1"] == ("w", 100.0, 3.0)
    old = {**r, "m": ["price", "nocut_years"], "rows": {"1": ["q", 1, 1, 1, 1, [], [], [], [], "", None, None, [50.0, 3]]}}       # 指標の一覧が、いまと違う古いファイル(区分け・判定の材料の列も、まだない)
    assert livelog.summary(old)["1"] == ("q", 50.0, None)


def test_write_dataset_records_a_day_and_writes_the_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    s = {**st("1"), "name": "x", "signal": {**st("1")["signal"], "reasons": [{"id": RULE_IDS[0], "ok": True, "pts": 5, "text": "t", "category": "yield", "max": 10}]}}
    config.write_dataset([s], date(2026, 12, 17), sample=False, failed=[], generated_at="a")
    assert livelog.list_days(config.LIVE_DIR) == ["2026-12-01"]                    # 記録の日付は、株価の日付
    row = livelog.read_day(config.LIVE_DIR, "2026-12-01")["rows"]["1"]
    assert row[8][0] == 5.0                                                          # 詳細の根拠から、ルールごとの点を取る
    assert json.loads(config.LIVE_CHECK_PATH.read_text())["days"] == 1
    config.write_dataset([s], date(2026, 12, 17), sample=False, failed=[], generated_at="b")      # 同じ株価の日付は、二重に記録しない
    assert livelog.list_days(config.LIVE_DIR) == ["2026-12-01"]
    for p in config.LIVE_DIR.glob("*"):
        p.unlink()
    config.write_dataset([s], date(2026, 12, 18), sample=True, failed=[], generated_at="c")      # サンプルでは、記録しない
    assert livelog.list_days(config.LIVE_DIR) == []


def _risk(level, **kw):
    s = st(kw.pop("code"), **kw)
    s["cut_risk"] = {"level": level, "pts": 0, "factors": []}
    return s


def test_risk_keys_reads_the_level_by_the_files_header():
    r = rec("2026-12-01", [_risk("低", code="1"), _risk("高", code="2"), _risk(None, code="3"), st("4")])
    assert livelog.risk_keys(r) == {"1": "rl", "2": "rh"}              # 判定不可と、減配リスクのない銘柄は、入らない
    old = {k: v for k, v in r.items() if k != "x"}
    assert livelog.risk_keys(old) == {}                                # この項目が入る前の、古い記録は、空


def test_evaluate_also_groups_by_cut_risk_level_and_counts_real_cuts(tmp_path):
    live = tmp_path / "live"
    put(live, "2026-01-01", [_risk("高", code="1", price=100, ttm=4.0), _risk("低", code="2", price=100, ttm=4.0),
                             _risk("低", code="3", price=100, ttm=4.0)])
    put(live, "2026-01-31", [_risk("高", code="1", price=90, ttm=2.0), _risk("低", code="2", price=110, ttm=4.0),
                             _risk("低", code="3", price=110, ttm=4.0)])      # 高リスクの1銘柄だけ、配当が半分になった
    r = livecheck.evaluate(live, "2026-02-01")
    assert {"rl", "rm", "rh"} <= {g["key"] for g in r["groups"]}
    cells = r["months"][0]["cells"]
    high, low = cells["rh"][0], cells["rl"][0]
    assert high[1] == 1 and low[1] == 2                                # 件数
    assert high[5] == 100.0 and low[5] == 0.0                          # 減配の割合
    assert high[2] == -10.0 and low[2] == 10.0                         # 株価の変化


def _outlook(pts_by_rule, code="1", **kw):
    """増配の見込みの4つのルールの点を、記録の「ルールごとの点」に入れた銘柄(details の reasons 経由)"""
    return st(code, **kw), {"reasons": [{"id": n, "ok": True, "pts": p} for n, p in pts_by_rule.items()]}


def test_outlook_keys_band_the_four_dividend_growth_rules_from_recorded_points():
    from pipeline.scoring import OUTLOOK_RULES, WEIGHTS
    full = {n: WEIGHTS[n] for n in OUTLOOK_RULES}                             # 満点 → 高
    mid = {n: WEIGHTS[n] * 0.6 for n in OUTLOOK_RULES}                        # 60% → 中
    low = {n: WEIGHTS[n] * 0.2 for n in OUTLOOK_RULES}                        # 20% → 低
    part = {OUTLOOK_RULES[0]: WEIGHTS[OUTLOOK_RULES[0]]}                      # 使えた配点が、半分未満(5/17) → 帯に入れない
    stocks, details = [], {}
    for code, pts in (("1", full), ("2", mid), ("3", low), ("4", part), ("5", {})):
        s, d = _outlook(pts, code=code)
        stocks.append(s)
        details[code] = d
    r = rec("2026-12-01", stocks, details)
    assert livelog.outlook_keys(r) == {"1": "gh", "2": "gm", "3": "gl"}
    old = {k: v for k, v in r.items() if k != "r"}
    assert livelog.outlook_keys(old) == {}                                    # ルールの一覧がない古い記録は、空


def test_evaluate_groups_by_dividend_growth_outlook_and_counts_real_raises(tmp_path):
    from pipeline.scoring import OUTLOOK_RULES, WEIGHTS
    hi = {n: WEIGHTS[n] for n in OUTLOOK_RULES}
    lo = {n: 0.0 for n in OUTLOOK_RULES}
    def day(price_hi, ttm_hi, price_lo, ttm_lo):
        (a, da), (b, db) = _outlook(hi, code="1", price=price_hi, ttm=ttm_hi), _outlook(lo, code="2", price=price_lo, ttm=ttm_lo)
        return [a, b], {"1": da, "2": db}
    live = tmp_path / "live"
    s, d = day(100, 4.0, 100, 4.0)
    put(live, "2026-01-01", s, d)
    s, d = day(110, 5.0, 90, 4.0)                  # 見込み高の銘柄だけ、配当が25%増えた
    put(live, "2026-01-31", s, d)
    r = livecheck.evaluate(live, "2026-02-01")
    assert {"gl", "gm", "gh"} <= {g["key"] for g in r["groups"]}
    cells = r["months"][0]["cells"]
    high, low = cells["gh"][0], cells["gl"][0]
    assert high[1] == 1 and low[1] == 1
    assert high[6] == 100.0 and low[6] == 0.0      # 増配の割合
    assert high[2] == 10.0 and low[2] == -10.0     # 株価の変化
