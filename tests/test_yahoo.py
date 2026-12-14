import pandas as pd

from pipeline import yahoo


def stmt(rows):
    cols = [pd.Timestamp("2025-03-31"), pd.Timestamp("2024-03-31")]
    return pd.DataFrame(rows, index=cols).T


def test_first_value_takes_the_first_available_key_in_order():
    df = stmt([{"Operating Revenue": 100.0, "Total Revenue": 120.0}, {"Operating Revenue": 90.0, "Total Revenue": float("nan")}])
    keys = ("Total Revenue", "Operating Revenue")
    assert yahoo.first_value(df, df.columns[0], keys) == 120.0          # 先頭の候補があれば、それを使う
    assert yahoo.first_value(df, df.columns[1], keys) == 90.0           # 先頭が欠損なら、次の候補


def test_first_value_finds_revenue_when_only_operating_revenue_exists():
    """日本株は、Total Revenue がなく Operating Revenue だけのことが多い(これまで、売上高が全銘柄で取れていなかった)"""
    df = stmt([{"Operating Revenue": 18915995000000.0}, {"Operating Revenue": 18617601000000.0}])
    assert yahoo.first_value(df, df.columns[0], ("Total Revenue", "Operating Revenue")) == 18915995000000.0


def test_first_value_returns_none_when_no_key_has_a_value():
    df = stmt([{"Net Income": 1.0}, {"Net Income": 2.0}])
    assert yahoo.first_value(df, df.columns[0], ("Total Revenue", "Operating Revenue")) is None


class FakeTicker:
    """yfinance.Ticker の代わり(ネットワークに繋がない)。日本株の形(Total Revenue がなく Operating Revenue だけ)を返す"""
    def __init__(self, symbol):
        idx = pd.bdate_range("2015-12-01", "2026-12-01")
        self._hist = pd.DataFrame({"Close": 1000.0, "Volume": 10000.0}, index=idx)
        self.dividends = pd.Series({pd.Timestamp("2026-03-30"): 30.0, pd.Timestamp("2025-09-29"): 30.0})
        self.info = {"trailingPE": 10.0, "fiftyTwoWeekHigh": 1200.0, "fiftyTwoWeekLow": 800.0, "beta": 0.8}
        cols = [pd.Timestamp("2026-03-31"), pd.Timestamp("2025-03-31")]
        self.financials = pd.DataFrame({cols[0]: {"Operating Revenue": 200.0, "Operating Income": 20.0, "Net Income": 15.0},
                                        cols[1]: {"Operating Revenue": 180.0, "Operating Income": 18.0, "Net Income": 14.0}})
        self.balance_sheet = pd.DataFrame({cols[0]: {"Stockholders Equity": 100.0, "Ordinary Shares Number": 10.0, "Total Assets": 300.0}})
        self.cashflow = pd.DataFrame({cols[0]: {"Operating Cash Flow": 30.0, "Cash Dividends Paid": -5.0}})
        qc = [pd.Timestamp("2026-06-30"), pd.Timestamp("2026-03-31")]
        self.quarterly_income_stmt = pd.DataFrame({qc[0]: {"Operating Revenue": 55.0, "Net Income": 4.0},   # 営業利益の行が無い(銀行など)
                                                   qc[1]: {"Operating Revenue": 50.0, "Operating Income": 6.0, "Net Income": 5.0}})

    def history(self, **kw):
        return self._hist


def test_fetch_returns_financials_balance_and_cashflow_with_revenue(monkeypatch):
    """fetch の中で、損益・貸借対照表・キャッシュフローの取得が、例外で黙って空になっていないこと
    (関数内の同じ名前が衝突して UnboundLocalError になり、全銘柄の損益が空になったことがある)"""
    monkeypatch.setattr(yahoo.yf, "Ticker", FakeTicker)
    raw = yahoo.fetch("9999", "", name="テスト")
    assert [f["year"] for f in raw["financials"]] == [2025, 2026]
    assert raw["financials"][-1]["revenue"] == 200.0 and raw["financials"][-1]["op_income"] == 20.0
    assert raw["balance"][0]["equity"] == 100.0 and raw["balance"][0]["assets"] == 300.0
    assert raw["cashflow"][0]["div_paid"] == 5.0


def test_fetch_returns_quarterly_and_52w_for_display(monkeypatch):
    """四半期の損益(古い順)と、52週の高値・安値・ベータが取れること。営業利益の行が無い四半期は None"""
    monkeypatch.setattr(yahoo.yf, "Ticker", FakeTicker)
    raw = yahoo.fetch("9999", "", name="テスト")
    assert [q["period_end"] for q in raw["quarterly"]] == ["2026-03-31", "2026-06-30"]
    assert raw["quarterly"][-1]["revenue"] == 55.0 and raw["quarterly"][-1]["op_income"] is None
    f = raw["fundamentals"]
    assert (f["w52_high"], f["w52_low"], f["beta"]) == (1200.0, 800.0, 0.8)


class CalTicker:
    def __init__(self, cal):
        self._cal = cal

    @property
    def calendar(self):
        if isinstance(self._cal, Exception):
            raise self._cal
        return self._cal


def test_calendar_earnings_picks_the_nearest_future_date(monkeypatch):
    import datetime as dt
    today = datetime_today = dt.datetime.now(dt.timezone.utc).date()
    past, soon, later = today - dt.timedelta(days=30), today + dt.timedelta(days=20), today + dt.timedelta(days=60)
    assert yahoo.calendar_earnings(CalTicker({"Earnings Date": [later, past, soon]})) == soon.isoformat()
    assert yahoo.calendar_earnings(CalTicker({"Earnings Date": [past]})) is None     # 過去だけなら、次の決算日ではない


def test_calendar_earnings_never_raises():
    assert yahoo.calendar_earnings(CalTicker(RuntimeError("boom"))) is None
    assert yahoo.calendar_earnings(CalTicker({})) is None
    assert yahoo.calendar_earnings(CalTicker(None)) is None
    assert yahoo.calendar_earnings(CalTicker({"Earnings Date": ["2027-02-04"]})) is None   # 日付の型でない値は、無視する
