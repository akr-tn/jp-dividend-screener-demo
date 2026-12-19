import threading

import pandas as pd
import pytest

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


# ---------- 差分の更新(株価・配当・info だけを足す) ----------
from datetime import date, timedelta   # noqa: E402

import pytest   # noqa: E402

TODAY = date(2026, 12, 10)


def raw_old(days=300, price=1000.0, last=TODAY - timedelta(days=3), full_on="2026-12-07", earnings_date=None):
    """保存済みの生データ(株価は last の日まで、毎日 price。配当は半年ごと)"""
    prices = [((last - timedelta(days=i)).isoformat(), price) for i in range(days)][::-1]
    return {"code": "9999", "name": "保存時の名称", "sector": "保存時の業種", "prices": prices,
            "dividends": [("2026-03-30", 30.0), ("2025-09-29", 30.0)], "avg_turnover": 1e8,
            "profile": {"business": "old"}, "fundamentals": {"per": 10.0, "earnings_date": earnings_date, "market_cap": 1e10},
            "financials": [{"year": 2025}], "balance": [{"b": 1}], "cashflow": [{"c": 1}], "quarterly": [{"q": 1}], "full_on": full_on}


def light(prices, divs=(), split=False, info=None, avg=2e8):
    return {"prices": prices, "dividends": list(divs), "split": split, "avg_turnover": avg, "info": info if info is not None else {"trailingPE": 12.0}}


def tail_from(raw, n_overlap=10, new_days=3, price=None, last_close=None):
    """保存済みの、末尾 n_overlap 日(重なり)と、そのあとの new_days 日からなる差分"""
    base = raw["prices"][-n_overlap:]
    out = [(d, c if price is None else price) for d, c in base]
    d0 = date.fromisoformat(base[-1][0])
    out += [((d0 + timedelta(days=i + 1)).isoformat(), last_close or raw["prices"][-1][1]) for i in range(new_days)]
    return out


def test_merge_light_appends_new_prices_and_keeps_financials():
    raw = raw_old()
    new = yahoo.merge_light(raw, light(tail_from(raw, new_days=3), info={"trailingPE": 12.0, "marketCap": 2e10}), TODAY)
    assert new["prices"][-1][0] == (date.fromisoformat(raw["prices"][-1][0]) + timedelta(days=3)).isoformat()
    assert len(new["prices"]) == len(raw["prices"]) + 3                                  # 重なった分は、二重にならない
    assert [p[0] for p in new["prices"]] == sorted({p[0] for p in new["prices"]})         # 日付の昇順・重複なし
    assert new["fundamentals"]["per"] == 12.0 and new["fundamentals"]["market_cap"] == 2e10   # info の指標は、新しい値
    assert new["financials"] == raw["financials"] and new["balance"] == raw["balance"]    # 決算などは、保存済みのまま
    assert new["cashflow"] == raw["cashflow"] and new["quarterly"] == raw["quarterly"]
    assert new["full_on"] == "2026-12-07" and new["name"] == "保存時の名称" and new["avg_turnover"] == 2e8
    assert raw["prices"] != new["prices"] and len(raw["prices"]) == 300                   # 元のデータは変えない


def test_merge_light_keeps_the_stored_earnings_date():
    """決算の予定日は、全部を取るときだけ更新する(差分では、info から作り直さない)"""
    raw = raw_old(earnings_date="2027-02-05")
    new = yahoo.merge_light(raw, light(tail_from(raw)), TODAY)
    assert new["fundamentals"]["earnings_date"] == "2027-02-05"


def test_merge_light_replaces_dividends_in_the_window_and_keeps_older_ones():
    raw = raw_old()
    raw["dividends"] = [("2024-03-28", 25.0), ("2026-12-02", 999.0)]                      # 12/02 は、差分の窓の中(Yahooの今の値で置き換える)
    tail = tail_from(raw, n_overlap=10, new_days=3)
    new = yahoo.merge_light(raw, light(tail, divs=[("2026-12-02", 31.0), ("2026-12-09", 5.0)]), TODAY)
    assert new["dividends"] == [("2024-03-28", 25.0), ("2026-12-02", 31.0), ("2026-12-09", 5.0)]


def test_merge_light_needs_full_on_stock_split():
    raw = raw_old()
    with pytest.raises(yahoo.NeedFull, match="分割"):
        yahoo.merge_light(raw, light(tail_from(raw), split=True), TODAY)


def test_merge_light_needs_full_when_past_closes_were_rewritten():
    """同じ日の終値が合わない=株式分割などで、過去の株価が書き換わった(分割の列に出なくても、検知する)"""
    raw = raw_old(price=1000.0)
    with pytest.raises(yahoo.NeedFull, match="合いません"):
        yahoo.merge_light(raw, light(tail_from(raw, price=500.0)), TODAY)
    ok = yahoo.merge_light(raw, light(tail_from(raw, price=1003.0)), TODAY)               # 0.3%のずれは、許す(0.5%まで)
    assert len(ok["prices"]) == 303


def test_merge_light_ignores_the_stored_last_day_which_may_be_intraday():
    """保存済みの、いちばん新しい日は、場中の途中の値のことがあるので、ずれても、全部取り直さない。新しい値で置き換える"""
    raw = raw_old(price=1000.0)
    tail = tail_from(raw, n_overlap=10, new_days=0)
    tail[-1] = (tail[-1][0], 1030.0)                                                      # 最終日だけ、確定値で変わった
    new = yahoo.merge_light(raw, light(tail), TODAY)
    assert new["prices"][-1] == (raw["prices"][-1][0], 1030.0) and len(new["prices"]) == 300


def test_merge_light_needs_full_when_stored_data_is_too_old():
    raw = raw_old(last=TODAY - timedelta(days=200))
    far = [((TODAY - timedelta(days=i)).isoformat(), 1000.0) for i in range(90)][::-1]    # 差分の窓(約4か月)と、重ならない
    with pytest.raises(yahoo.NeedFull, match="重なる"):
        yahoo.merge_light(raw, light(far), TODAY)


def test_merge_light_trims_prices_to_eleven_years_but_keeps_all_dividends():
    raw = raw_old(days=10)
    raw["prices"] = [("2015-01-05", 900.0)] + raw["prices"]
    raw["dividends"] = [("2015-03-30", 10.0), ("2026-03-30", 30.0)]
    new = yahoo.merge_light(raw, light(tail_from(raw, n_overlap=5)), TODAY)
    assert new["prices"][0][0] >= (TODAY - timedelta(days=11 * 365 + 3)).isoformat()      # 株価は、11年より古い分を落とす
    # 配当は、古い分も落とさない(連続増配・非減配を、取得できる限り長く数えるため)
    assert new["dividends"] == [("2015-03-30", 10.0), ("2026-03-30", 30.0)]


def test_merge_light_keeps_old_fundamentals_when_info_is_missing():
    raw = raw_old()
    new = yahoo.merge_light(raw, light(tail_from(raw), info={}, avg=None), TODAY)
    assert new["fundamentals"] == raw["fundamentals"] and new["profile"] == raw["profile"]
    assert new["avg_turnover"] == raw["avg_turnover"]                                      # 取れなかった項目は、前回のまま


def test_needs_full_rules():
    assert yahoo.needs_full(raw_old(full_on=None), TODAY)                                  # 全部を取った記録がない
    assert not yahoo.needs_full(raw_old(earnings_date=None), TODAY)                        # 決算日が分からなければ、差分でよい
    assert not yahoo.needs_full(raw_old(earnings_date="2027-02-05"), TODAY)                # 先の決算日
    assert not yahoo.needs_full(raw_old(earnings_date="2026-12-10", full_on="2026-12-07"), TODAY)   # 決算発表の当日は、まだ(翌日から)
    assert yahoo.needs_full(raw_old(earnings_date="2026-12-09", full_on="2026-12-07"), TODAY)        # 発表の翌日以降で、発表の前に取った
    assert yahoo.needs_full(raw_old(earnings_date="2026-12-09", full_on="2026-12-09"), TODAY)        # 発表の日に取っただけ(決算はまだ載っていないかも)
    assert not yahoo.needs_full(raw_old(earnings_date="2026-12-08", full_on="2026-12-10"), TODAY)    # 発表の2日後に取り直した=もう、よい


class LightTicker:
    """fetch_light 用。履歴(配当・株式分割の列つき)と info を返す"""
    split = 0.0
    info_error = None

    def __init__(self, symbol):
        idx = pd.bdate_range("2026-08-10", "2026-12-09")
        self._hist = pd.DataFrame({"Close": 1000.0, "Volume": 10000.0, "Dividends": 0.0, "Stock Splits": 0.0}, index=idx)
        self._hist.loc[pd.Timestamp("2026-09-29"), "Dividends"] = 30.0
        self._hist.iloc[-1, self._hist.columns.get_loc("Stock Splits")] = type(self).split

    def history(self, **kw):
        assert kw["period"] == yahoo.LIGHT_PERIOD and kw["auto_adjust"] is False
        return self._hist

    @property
    def info(self):
        if type(self).info_error:
            raise type(self).info_error
        return {"trailingPE": 11.0}


def test_fetch_light_reads_prices_dividends_turnover_and_info(monkeypatch):
    monkeypatch.setattr(yahoo.yf, "Ticker", LightTicker)
    r = yahoo.fetch_light("9999")
    assert r["prices"][-1] == ("2026-12-09", 1000.0) and r["dividends"] == [("2026-09-29", 30.0)]
    assert r["split"] is False and r["avg_turnover"] == 1000.0 * 10000.0 and r["info"] == {"trailingPE": 11.0}


def test_fetch_light_flags_a_stock_split(monkeypatch):
    class Split(LightTicker):
        split = 2.0
    monkeypatch.setattr(yahoo.yf, "Ticker", Split)
    assert yahoo.fetch_light("9999")["split"] is True


def test_fetch_light_raises_nodataerror_without_prices(monkeypatch):
    class Empty(LightTicker):
        def history(self, **kw):
            return pd.DataFrame({"Close": [], "Volume": [], "Dividends": [], "Stock Splits": []})
    monkeypatch.setattr(yahoo.yf, "Ticker", Empty)
    with pytest.raises(yahoo.NoDataError):
        yahoo.fetch_light("9999")


def test_get_info_retries_once_then_falls_back_to_empty(monkeypatch):
    monkeypatch.setattr(yahoo.time, "sleep", lambda s: None)

    class T:
        calls = 0

        @property
        def info(self):
            T.calls += 1
            raise RuntimeError("HTTP Error 404: Quote not found")
    assert yahoo.get_info(T()) == {} and T.calls == 2                                      # 2回で、あきらめる(銘柄全体を、取り直さない)


def test_get_info_lets_rate_limits_through():
    class T:
        @property
        def info(self):
            raise RuntimeError("429 Too Many Requests")
    with pytest.raises(RuntimeError, match="429"):
        yahoo.get_info(T())                                                                # 制限は、全体で待って、取り直す


def test_fetch_records_the_full_fetch_date(monkeypatch):
    monkeypatch.setattr(yahoo.yf, "Ticker", FakeTicker)
    assert yahoo.fetch("9999", "")["full_on"] == date.today().isoformat()


# ---- info が空のときの、認証のやり直しと取り直し ----

class InfoTicker:
    """info を、呼ぶたびに、決めた順で返す(例外は、そのまま投げる)"""
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    @property
    def info(self):
        self.calls += 1
        r = self.replies.pop(0) if self.replies else {}
        if isinstance(r, Exception):
            raise r
        return r


def _no_wait(monkeypatch):
    monkeypatch.setattr(yahoo.time, "sleep", lambda s: None)
    resets = []
    monkeypatch.setattr(yahoo, "reset_auth", lambda force=False: resets.append(force) or True)
    return resets


def test_info_ok_needs_some_real_content():
    assert not yahoo.info_ok({}) and not yahoo.info_ok(None) and not yahoo.info_ok({"trailingPE": None})
    assert yahoo.info_ok({"marketCap": 1e12}) and yahoo.info_ok({"longBusinessSummary": "x"})


def test_get_info_resets_auth_and_retries_when_empty(monkeypatch):
    resets = _no_wait(monkeypatch)
    good = {"marketCap": 5e11, "trailingPE": 9.0}
    t = InfoTicker([{}, {}, good])                       # 2回、空(認証が無効)で、3回目に取れる
    assert yahoo.get_info(t) == good and t.calls == 3 and len(resets) == 2


def test_get_info_gives_up_after_three_and_returns_what_it_got(monkeypatch):
    resets = _no_wait(monkeypatch)
    t = InfoTicker([{}, {}, {}])
    assert yahoo.get_info(t) == {} and t.calls == 3 and len(resets) == 3


def test_get_info_resets_on_a_401_error_and_still_raises_on_rate_limit(monkeypatch):
    resets = _no_wait(monkeypatch)
    good = {"marketCap": 1.0}
    t = InfoTicker([RuntimeError('HTTP Error 401: {"description":"Invalid Crumb"}'), good])
    assert yahoo.get_info(t) == good and resets == [False]
    with pytest.raises(Exception, match="Too Many Requests"):
        yahoo.get_info(InfoTicker([RuntimeError("Too Many Requests")]))


def test_reset_auth_is_rate_limited_and_survives_a_missing_internal(monkeypatch):
    monkeypatch.setattr(yahoo, "_AUTH_RESET_AT", [0.0])

    class D:
        _cookie_lock = threading.Lock()
        _crumb, _cookie = "c", "k"
        _session = None
    d = D()
    monkeypatch.setattr(yahoo.yf.data, "YfData", lambda: d)
    assert yahoo.reset_auth() is True and d._crumb is None and d._cookie is None
    d._crumb = "again"
    assert yahoo.reset_auth() is False and d._crumb == "again"       # 20秒以内の、2回目は、やり直さない
    assert yahoo.reset_auth(force=True) is True and d._crumb is None
    monkeypatch.setattr(yahoo.yf.data, "YfData", lambda: (_ for _ in ()).throw(AttributeError("gone")))
    assert yahoo.reset_auth(force=True) is False                       # 内部が変わっても、止まらない


def test_refill_info_fills_profile_and_fundamentals_and_keeps_the_earnings_date(monkeypatch):
    monkeypatch.setattr(yahoo, "get_info", lambda t: {"marketCap": 2e12, "trailingPE": 8.4, "longBusinessSummary": "住宅"})
    monkeypatch.setattr(yahoo.yf, "Ticker", lambda s: object())
    raw = {"code": "1928", "fundamentals": {"market_cap": None, "earnings_date": "2027-03-01"}, "profile": {}}
    assert yahoo.info_missing(raw)
    new = yahoo.refill_info(raw)
    assert new["fundamentals"]["market_cap"] == 2e12 and new["fundamentals"]["per"] == 8.4
    assert new["fundamentals"]["earnings_date"] == "2027-03-01" and new["profile"]["business"] == "住宅"
    assert not yahoo.info_missing(new) and raw["fundamentals"]["market_cap"] is None     # 元は、変えない
    monkeypatch.setattr(yahoo, "get_info", lambda t: {})
    assert yahoo.refill_info(raw) is raw                                                  # 取れなければ、そのまま
