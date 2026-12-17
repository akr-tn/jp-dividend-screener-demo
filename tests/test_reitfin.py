"""J-REITの決算の数字から、財務の指標(近似)を計算する(pipeline/reitfin.py)。"""
import pandas as pd

from pipeline import reit, reitfin
from tests.test_reit import raw_reit

D1, D2 = "2026-07-31", "2025-07-31"


def fin(**over):
    base = {
        "bs": {"Total Assets": [[D1, 500e8], [D2, 480e8]], "Total Debt": [[D1, 250e8], [D2, 240e8]], "Stockholders Equity": [[D1, 240e8], [D2, 235e8]]},
        "is": {"Net Income": [[D1, 18e8], [D2, 17e8]], "Reconciled Depreciation": [[D1, 7e8], [D2, 6.5e8]]},
        "cf": {"Operating Cash Flow": [[D1, 30e8], [D2, 28e8]], "Free Cash Flow": [[D1, 9e8], [D2, -1e8]],
               "Depreciation And Amortization": [[D1, 7.5e8], [D2, 6.5e8]], "Cash Dividends Paid": [[D1, -20e8], [D2, -19e8]]},
    }
    base.update(over)
    return base


def test_history_computes_ltv_equity_ffo_payout_and_cover():
    h = reitfin.build_history(fin())
    assert [r["period"] for r in h] == [D1, D2]          # 新しい順
    r = h[0]
    assert r["ltv"] == 50.0 and r["equity_ratio"] == 48.0
    assert r["ffo"] == round(18e8 + 7.5e8)              # 純利益 + 減価償却費(キャッシュフローの値を優先)
    assert r["payout_ffo"] == round(20e8 / (18e8 + 7.5e8) * 100, 1)
    assert r["ocf_cover"] == 1.5 and r["ocf"] == round(30e8) and r["fcf"] == round(9e8)


def test_depreciation_falls_back_to_income_statement():
    f = fin()
    del f["cf"]["Depreciation And Amortization"]
    assert reitfin.build_history(f)[0]["ffo"] == round(18e8 + 7e8)


def test_missing_pieces_become_none_not_errors():
    f = fin()
    f["cf"] = {}
    r = reitfin.build_history(f)[0]
    assert r["ltv"] == 50.0 and r["payout_ffo"] is None and r["ocf_cover"] is None
    assert reitfin.build_history({}) == [] and reitfin.build_history(None) == []
    assert reitfin.latest([]) == {"fin_period": None, "ltv": None, "equity_ratio": None, "ffo": None, "payout_ffo": None, "ocf_cover": None}


def test_negative_ffo_has_no_payout_ratio():
    f = fin()
    f["is"]["Net Income"] = [[D1, -30e8], [D2, 17e8]]
    assert reitfin.build_history(f)[0]["payout_ffo"] is None      # FFOが0以下なら、割合は出さない


def test_periods_are_matched_by_date_across_tables():
    f = fin()
    f["cf"]["Cash Dividends Paid"] = [["2026-01-31", -1e8]]    # 決算日が合わない表は、混ぜない
    h = {r["period"]: r for r in reitfin.build_history(f)}
    assert h[D1]["payout_ffo"] is None and h[D1]["ocf_cover"] is None      # D1 の分配金が、別の日の値に置き換わっているので、計算しない
    assert "2026-01-31" not in h            # 分配金だけの期(ほかの数字がない)は、計算できないので、入れない


def test_extract_reads_yahoo_frame_newest_first_and_skips_nan():
    cols = [pd.Timestamp(D1), pd.Timestamp(D2)]
    df = pd.DataFrame({cols[0]: [500e8, float("nan")], cols[1]: [480e8, 1.0]}, index=["Total Assets", "Total Debt"])
    out = reitfin.extract(df, ("Total Assets", "Total Debt", "Not There"))
    assert out["Total Assets"] == [[D1, 500e8], [D2, 480e8]]
    assert out["Total Debt"] == [[D1, None], [D2, 1.0]]
    assert "Not There" not in out and reitfin.extract(None, ("Total Assets",)) == {}


def test_fetch_fin_survives_a_failing_statement():
    class T:
        balance_sheet = pd.DataFrame({pd.Timestamp(D1): [500e8]}, index=["Total Assets"])
        financials = None
        @property
        def cashflow(self):
            raise RuntimeError("boom")
    out = reitfin.fetch_fin(T())
    assert out["bs"]["Total Assets"] == [[D1, 500e8]] and out["is"] == {} and out["cf"] == {}


def test_build_adds_metrics_and_history_and_old_cache_without_fin_still_builds():
    raw = raw_reit()
    old = reit.build(raw, None)                                  # 保存済みの古い生データには、fin がない
    assert old["metrics"]["ltv"] is None and old["fin"] == []
    new = reit.build({**raw, "fin": fin()}, None)
    m = new["metrics"]
    assert m["ltv"] == 50.0 and m["fin_period"] == D1 and m["payout_ffo"] is not None
    assert len(new["fin"]) == 2 and new["fin"][0]["period"] == D1


def test_sample_data_has_financials():
    out = reit.build(reit.gen("8951", {"code": "8951", "name": "テスト", "group": "オフィス"}, __import__("datetime").date(2026, 12, 17)), None)
    assert len(out["fin"]) == 4 and out["metrics"]["ltv"] is not None
