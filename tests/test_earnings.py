"""決算短信からの、直近の決算。項目名・文脈名は、TDnet の決算短信のタクソノミ(tse-ed-t)に合わせている"""
from pipeline import earnings as er
from pipeline import forecast as fc

Q2 = "CurrentAccumulatedQ2Duration_ConsolidatedMember_ResultMember"
PRIOR = "PriorAccumulatedQ2Duration_ConsolidatedMember_ResultMember"
PLAN = "CurrentYearDuration_ConsolidatedMember_ForecastMember"
TITLE = "2027年3月期 第2四半期(中間期)決算短信〔日本基準〕(連結)"


def nf(name, ctx, val, scale="6", sign=""):
    s = f' sign="{sign}"' if sign else ""
    return f'<ix:nonFraction name="tse-ed-t:{name}" contextRef="{ctx}" unitRef="JPY" scale="{scale}"{s}>{val}</ix:nonFraction>'


def q2(sales="10,000", sales_yoy="5.0", op="1,200", op_yoy="10.0", plan="2,000", plan_yoy="8.0", sign=""):
    return (nf("NetSales", Q2, sales) + nf("ChangeInNetSales", Q2, sales_yoy, "-2") + nf("OperatingIncome", Q2, op)
            + nf("ChangeInOperatingIncome", Q2, op_yoy, "-2", sign) + nf("OperatingIncome", PLAN, plan)
            + nf("ChangeInOperatingIncome", PLAN, plan_yoy, "-2"))


def rec(htm, t="2026-11-13", doc="1", title=TITLE, div=None):
    return er.parse(htm, title, fc.fy_of_title(title), t, doc, div)


def test_parse_interim_amounts_in_yen_and_signed_changes():
    r = rec(q2(op_yoy="13.0", sign="-"))
    assert (r["q"], r["fy"], r["fm"]) == (2, 2027, 3)
    assert r["result"]["sales"] == {"v": 10_000_000_000.0, "yoy": 5.0}
    assert r["result"]["op"]["yoy"] == -13.0
    assert r["plan"]["fy"] == 2027 and r["plan"]["op"]["v"] == 2_000_000_000.0


def test_full_year_uses_next_year_forecast_and_computes_missing_yoy():
    htm = (nf("RevenueIFRS", "CurrentYearDuration_ConsolidatedMember_ResultMember", "110")
           + nf("RevenueIFRS", "PriorYearDuration_ConsolidatedMember_ResultMember", "100")
           + nf("RevenueIFRS", "NextYearDuration_ConsolidatedMember_ForecastMember", "120"))
    r = rec(htm, title="2026年12月期 決算短信〔IFRS〕(連結)")
    assert r["q"] == 4 and r["result"]["sales"]["yoy"] == 10.0 and r["plan"]["fy"] == 2027


def test_consolidated_wins_and_nothing_without_results():
    htm = nf("NetSales", "CurrentAccumulatedQ2Duration_NonConsolidatedMember_ResultMember", "1") + nf("NetSales", Q2, "9")
    assert rec(htm)["result"]["sales"]["v"] == 9_000_000.0
    assert rec(nf("OperatingIncome", PLAN, "1")) is None


def test_evaluate_good_and_progress():
    e = er.evaluate(rec(q2()))
    assert e["verdict"] == "順調" and e["progress"] == {"label": "営業利益", "rate": 60.0, "pace": 50}
    assert e["points"][0]["text"] == "増収増益・営業利益は前年比+10.0%"


def test_evaluate_caution_on_big_drop_and_loss():
    assert er.evaluate(rec(q2(op_yoy="25.0", sign="-")))["verdict"] == "注意"
    htm = (nf("OperatingIncome", Q2, "5", sign="-") + nf("OperatingIncome", PRIOR, "10"))
    e = er.evaluate(rec(htm))
    assert e["verdict"] == "注意" and e["points"][0]["text"] == "営業利益が赤字転落"
    assert er.evaluate(None) is None


def test_merge_keeps_newest_and_reports_revisions():
    old = rec(q2(), t="2026-08-07", doc="1")
    old = {**old, "plan": {"fy": 2027, "op": {"v": 2_500_000_000.0, "yoy": 30.0}}, "div": {"fy": 2027, "annual": 100.0}}
    new = {**rec(q2()), "div": {"fy": 2027, "annual": 110.0}}
    m = er.merge(old, new)
    assert [(r["label"], r["up"]) for r in m["revisions"]] == [("営業利益の通期予想", False), ("年間配当の予想", True)]
    assert er.evaluate(m)["verdict"] == "注意"                  # 下方修正
    assert er.merge(new, old) is new                              # 古いものは、上書きしない
    split = {**new, "div": {"fy": 2027, "annual": 40.0}, "plan": old["plan"]}
    assert "revisions" not in er.merge(old, split)                # 分割の疑いがある配当は、修正にしない


def test_a_loss_is_never_reported_as_profit_growth():
    htm = (nf("OperatingIncome", Q2, "630", sign="-") + nf("ChangeInOperatingIncome", Q2, "15.9", "-2")
           + nf("NetSales", Q2, "1,000") + nf("OperatingIncome", PLAN, "10", sign="-"))
    e = er.evaluate(rec(htm))
    assert e["verdict"] == "注意"
    assert [p["text"] for p in e["points"]] == ["営業利益が赤字", "会社の通期予想(2027年3月期)は、営業利益が赤字"]
