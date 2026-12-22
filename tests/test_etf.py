import json
from datetime import date, timedelta

import pytest

from pipeline import config, etf, fetch, rawcache
from pipeline.fetch import run_etf as real_run_etf   # conftest が差し替える前の、本物

TODAY = date(2026, 12, 10)
META = {"symbol": "TST", "name": "テストETF", "group": "高配当"}


def raw_etf(price=100.0, quarterly=1.0, years=11, grow=0.0, start_partial=False, info=None):
    """一定の株価・四半期ごとの分配のETF。grow は、毎年の分配の増え方(割合)。"""
    start = TODAY - timedelta(days=years * 365)
    prices, d = [], start
    while d <= TODAY:
        if d.weekday() < 5:
            prices.append((d.isoformat(), price))
        d += timedelta(days=1)
    divs, amt = [], quarterly
    first = start.year + (0 if not start_partial else 0)
    for y in range(first, TODAY.year + 1):
        for m in (3, 6, 9, 12):
            ds = date(y, m, 20)
            if start < ds <= TODAY:
                if start_partial and y == first and m < 12:
                    continue          # 最初の年は、12月の1回だけ分配された
                divs.append((ds.isoformat(), round(amt, 4)))
        amt *= 1 + grow
    return {"symbol": "TST", "meta": META, "prices": prices, "adj": prices[-1500:], "dividends": divs,
            "avg_turnover": 1e8, "info": info or {}, "fund": {"top": [], "sectors": {}, "stock_pct": None}}


def test_yield_and_streaks_for_steady_growth():
    out = etf.build(raw_etf(grow=0.05), TODAY)
    m = out["metrics"]
    assert m["price"] == 100.0 and m["payments_12m"] == 4
    assert m["yield"] == round(m["ttm_dividend"] / 100 * 100, 2)
    assert m["increase_years"] >= 8 and m["nocut_years"] >= 8
    assert m["div_cagr_5y"] == pytest.approx(5.0, abs=0.3) and m["div_cagr_3y"] == pytest.approx(5.0, abs=0.3)
    assert out["annual_dividends"][-1]["year"] == 2025          # 終わっていない今年(2026)は入れない
    assert [a["year"] for a in out["annual_dividends"]] == sorted(a["year"] for a in out["annual_dividends"])
    assert out["metrics"]["buy_yield"] is not None and out["yield_history"]


def test_flat_distributions_are_not_increases_but_not_cuts():
    m = etf.build(raw_etf(grow=0.0), TODAY)["metrics"]
    assert m["increase_years"] == 0 and m["nocut_years"] >= 8
    assert m["div_cagr_5y"] == 0.0


def test_first_partial_year_is_not_counted_as_an_increase():
    divs = [("2016-12-20", 1.0)] + [(f"{y}-{m:02d}-20", 1.0) for y in range(2017, 2026) for m in (3, 6, 9, 12)]
    annual = etf.full_year_dividends(divs, TODAY)
    assert 2016 not in annual and min(annual) == 2017 and annual[2017] == 4.0
    # 今年(終わっていない)も入らない
    assert 2026 not in etf.full_year_dividends(divs + [("2026-03-20", 1.0)], TODAY)


def test_cagr_needs_the_base_year_and_positive_values():
    assert etf.cagr({2020: 1.0, 2021: 1.1, 2022: 1.21, 2023: 1.331}, 3) == pytest.approx(10.0, abs=0.01)
    assert etf.cagr({2022: 1.0, 2023: 1.1}, 5) is None
    assert etf.cagr({2020: 0.0, 2023: 1.0}, 3) is None
    assert etf.cagr({}, 3) is None


def test_total_return_is_annualised_and_needs_enough_history():
    adj = [((TODAY - timedelta(days=d)).isoformat(), 100 * 1.1 ** ((1095 - d) / 365)) for d in range(1095, -1, -5)]
    adj.append((TODAY.isoformat(), 100 * 1.1 ** 3))
    assert etf.total_return(adj, TODAY, 3) == pytest.approx(10.0, abs=0.3)
    assert etf.total_return(adj, TODAY, 5) is None            # 5年分の履歴がない
    assert etf.total_return([], TODAY, 1) is None


def test_yahoo_fields_are_normalised():
    info = {"yield": 0.0229, "netExpenseRatio": 0.04, "totalAssets": 99e9, "longName": "Vanguard X", "fundInceptionDate": 1163116800}
    m = etf.build(raw_etf(info=info), TODAY)
    assert m["metrics"]["yield_yahoo"] == 2.29 and m["metrics"]["expense_ratio"] == 0.04
    assert m["metrics"]["aum"] == 99e9 and m["name_en"] == "Vanguard X" and m["name"] == "テストETF"
    assert m["inception"].startswith("2006-11")
    # 経費率が、年次報告の割合(0.0004)でだけ取れたときは、%に直す
    m2 = etf.build(raw_etf(info={"annualReportExpenseRatio": 0.0004}), TODAY)["metrics"]
    assert m2["expense_ratio"] == 0.04
    assert etf.build(raw_etf(), TODAY)["metrics"]["expense_ratio"] is None


def test_sectors_and_holdings_are_converted():
    raw = raw_etf()
    raw["fund"] = {"top": [{"symbol": "AVGO", "name": "Broadcom", "pct": 0.061095}], "stock_pct": 0.9972, "turnover_ratio": 0.11,
                   "sectors": {"technology": 0.1638, "financial_services": 0.2045, "weird_new": 0.01}, "description": "x" * 900}
    out = etf.build(raw, TODAY)
    assert out["top_holdings"] == [{"symbol": "AVGO", "name": "Broadcom", "pct": 6.1}]
    assert [s["label"] for s in out["sectors"]] == ["金融", "情報技術", "weird_new"]      # 多い順。知らない業種は、そのまま
    assert out["metrics"]["stock_pct"] == 99.7 and out["metrics"]["turnover_ratio"] == 11
    assert len(out["description"]) == etf.DESC_MAX + 1 and out["description"].endswith("…")


class FlatFx:
    """いつでも1ドル=150円の為替(テスト用)。"""
    def at(self, ds):
        return 150.0


def test_build_adds_technical_in_dollars_and_in_yen():
    out = etf.build(raw_etf(price=100.0), TODAY, FlatFx())
    t, tj = out["technical"], out["jpy"]["technical"]
    n = len(out["price_history"])
    assert len(t["ma"]["d200"]) == n == len(tj["ma"]["d200"])                # 株価のグラフと、同じ並び
    assert t["now"]["ma25"] == 100.0 and t["now"]["dev25"] == 0.0 and t["now"]["trend"] == "mixed"
    assert t["now"]["rsi14"] == 100.0 or t["now"]["rsi14"] is None or 0 <= t["now"]["rsi14"] <= 100
    assert tj["now"]["ma25"] == 15000 and tj["now"]["dev200"] == 0.0         # 円建て(1ドル=150円)の日足から


def test_technical_is_none_for_a_very_new_listing():
    raw = raw_etf(price=100.0, years=0)
    raw["prices"] = raw["prices"][-20:]                                       # 上場から1か月に満たない
    out = etf.build(raw, TODAY, FlatFx())
    assert out["technical"] is None and out["jpy"]["technical"] is None


def test_sample_dataset_has_every_configured_etf(tmp_path):
    etf.main()
    out = json.loads(config.ETF_DATA_PATH.read_text())
    cfg = config.load_etfs()
    assert out["sample"] is True and [e["symbol"] for e in out["etfs"]] == [e["symbol"] for e in cfg["etfs"]]
    assert {e["group"] for e in out["etfs"]} <= {g["name"] for g in cfg["groups"]}


def test_etfs_json_is_consistent():
    cfg = config.load_etfs()
    syms = [e["symbol"] for e in cfg["etfs"]]
    assert len(syms) == len(set(syms)) and all(s.isalpha() and s.isupper() for s in syms)
    assert {e["group"] for e in cfg["etfs"]} == {g["name"] for g in cfg["groups"]}


# ---- 取得・キャッシュ ----

def fake_fetch(failing=()):
    calls = []

    def f(symbol, meta, tries=3):
        calls.append(symbol)
        if symbol in failing:
            raise RuntimeError("no data")
        raw = raw_etf()
        raw["symbol"], raw["meta"] = symbol, meta
        return raw
    return f, calls


def test_run_fetches_writes_and_reuses_the_cache(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    f, calls = fake_fetch(failing={"HDV"})
    monkeypatch.setattr(etf, "fetch_retry", f)
    cfg = config.load_etfs()
    assert etf.run(refresh=True, today=TODAY) is True                 # 取得した → キャッシュを保存すべき
    out = json.loads(config.ETF_DATA_PATH.read_text())
    assert out["failed"] == ["HDV"] and "HDV" not in [e["symbol"] for e in out["etfs"]]
    assert len(out["etfs"]) == len(cfg["etfs"]) - 1 and out["sample"] is False and out["mock"] is False
    assert config.ETF_RAW_PATH.exists() and len(calls) == len(cfg["etfs"])
    # 2回目(再計算だけ): ネットワークには、繋がない。失敗したETFも、取り直さない
    f2, calls2 = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f2)
    assert etf.run(refresh=False, today=TODAY) is False
    assert calls2 == []
    assert json.loads(config.ETF_DATA_PATH.read_text())["failed"] == ["HDV"]


def test_reuse_fetches_only_newly_added_etfs_and_drops_removed(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    f, _ = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f)
    base = config.load_etfs()
    small = {"groups": base["groups"], "etfs": base["etfs"][:3]}
    monkeypatch.setattr(config, "load_etfs", lambda: small)
    etf.run(refresh=True, today=TODAY)
    bigger = {"groups": base["groups"], "etfs": [{**base["etfs"][0], "name": "改名"}] + base["etfs"][2:5]}   # 2番目を外し、3つ足す
    monkeypatch.setattr(config, "load_etfs", lambda: bigger)
    f2, calls2 = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f2)
    assert etf.run(refresh=False, today=TODAY) is True               # 新しく足した分を取ったので、保存する
    out = json.loads(config.ETF_DATA_PATH.read_text())
    syms = [e["symbol"] for e in out["etfs"]]
    assert syms == [e["symbol"] for e in bigger["etfs"]] and base["etfs"][1]["symbol"] not in syms
    assert sorted(calls2) == sorted(e["symbol"] for e in base["etfs"][3:5])
    assert out["etfs"][0]["name"] == "改名"                           # 名前は、今の etfs.json


def test_run_keeps_the_previous_file_when_nothing_is_fetched(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    config.ETF_DATA_PATH.write_text('{"keep": true}')
    f, _ = fake_fetch(failing={e["symbol"] for e in config.load_etfs()["etfs"]})
    monkeypatch.setattr(etf, "fetch_retry", f)
    assert etf.run(refresh=True, today=TODAY) is False
    assert json.loads(config.ETF_DATA_PATH.read_text()) == {"keep": True}
    assert not config.ETF_RAW_PATH.exists()


def test_etf_failure_never_breaks_the_stock_job(monkeypatch):
    def boom(refresh, today=None):
        raise RuntimeError("yahoo is down")
    monkeypatch.setattr(etf, "run", boom)
    assert real_run_etf() is False


def test_fetch_main_runs_etf_in_mock_mode_without_network(monkeypatch):
    monkeypatch.setattr(etf, "fetch_retry", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no network")))
    monkeypatch.setattr(config, "DATA_PATH", config.ETF_DATA_PATH.parent / "stocks.json")
    monkeypatch.setenv("USE_MOCK", "true")
    fetch.main()
    out = json.loads(config.ETF_DATA_PATH.read_text())
    assert out["mock"] is True and out["sample"] is True and len(out["etfs"]) > 0


# ---------- 円建て ----------

def fx_rates(rate=100.0, end="2026-12-08", days=4000):
    d0 = date.fromisoformat(end)
    return [((d0 - timedelta(days=days - i)).isoformat(), rate + i * 0.01) for i in range(days + 1)]


def test_fx_picks_the_rate_of_the_day_or_the_day_before():
    fx = etf.Fx([("2026-01-05", 150.0), ("2026-01-07", 152.0)])
    assert fx.at("2026-01-05") == 150.0 and fx.at("2026-01-06") == 150.0 and fx.at("2026-01-09") == 152.0
    assert fx.at("2025-12-01") == 150.0                    # それより前は、いちばん古い値
    assert fx.last == ("2026-01-07", 152.0)


def test_build_adds_yen_series_with_the_rate_of_each_day():
    raw = raw_etf(price=100.0, quarterly=1.0)
    plain = etf.build(raw, TODAY)
    assert plain["jpy"] is None                            # 為替がなければ、円の欄は作らない
    flat = etf.build(raw, TODAY, etf.Fx([("2000-01-01", 100.0)]))
    assert flat["jpy"]["price_history"][-1][1] == pytest.approx(plain["price_history"][-1][1] * 100, rel=1e-3)
    assert flat["jpy"]["ttm_dividend"] == pytest.approx(plain["metrics"]["ttm_dividend"] * 100, rel=1e-3)
    assert flat["jpy"]["ret_1y"] == pytest.approx(plain["metrics"]["ret_1y"], abs=0.1)      # 為替が動かなければ、円でもドルでも同じ
    weak = etf.build(raw, TODAY, etf.Fx(fx_rates()))       # 円安が進んだ(100円→140円)ので、円建てのほうがよい
    assert weak["jpy"]["ret_3y"] > weak["metrics"]["ret_3y"]
    assert [a["year"] for a in weak["jpy"]["annual_dividends"]] == [a["year"] for a in weak["annual_dividends"]]


def test_fx_summary_places_the_latest_rate_in_the_history():
    up = etf.fx_summary(etf.Fx(fx_rates(100.0)))                 # ずっと円安が進んだ(最新が、期間中の最高)
    assert up["percentile"] == 100 and up["dev_pct"] > 0 and up["max"] == etf.Fx(fx_rates(100.0)).last[1]
    assert up["years"] == pytest.approx(4000 / 365.25, abs=0.1)
    assert up["chg_1y"] == pytest.approx((up["max"] / (up["max"] - 3.65) - 1) * 100, abs=0.2)
    down = etf.fx_summary(etf.Fx([(d, 200.0 - (r - 100.0)) for d, r in fx_rates(100.0)]))   # ずっと円高が進んだ(最新が、期間中の最安)
    assert down["percentile"] < 5 and down["dev_pct"] < 0 and down["chg_1y"] < 0
    assert up["chart"][0][0] == fx_rates()[0][0] and up["chart"][-1][0] == etf.Fx(fx_rates()).last[0]     # 週ごとの推移。最初と最新を含む
    assert len(up["chart"]) < 900


def test_fx_summary_without_a_year_of_history_has_no_one_year_change():
    short = etf.fx_summary(etf.Fx(fx_rates(100.0, days=100)))
    assert short["chg_1y"] is None and short["percentile"] == 100


def test_ret_parts_split_the_yen_return_into_price_dividends_and_fx():
    raw = raw_etf(price=100.0, quarterly=1.0)
    raw["adj"] = [(d, round(p * 1.0002 ** i, 6)) for i, (d, p) in enumerate(raw["prices"][-1500:])]      # 株価は横ばいで、分配金の再投資だけで増える
    out = etf.build(raw, TODAY, etf.Fx(fx_rates()))
    parts = {p["years"]: p for p in out["jpy"]["ret_parts"]}
    assert set(parts) == {1, 3, 5}
    for y, k in ((1, "ret_1y"), (3, "ret_3y"), (5, "ret_5y")):
        p = parts[y]
        assert p["price"] == 0.0 and p["dividend"] > 0 and p["fx"] > 0               # 円安が進んだので、為替がプラス
        assert p["total"] == pytest.approx(out["jpy"][k], abs=0.1)                  # 円建てのリターンと、一致する
        assert (1 + p["price"] / 100) * (1 + p["dividend"] / 100) * (1 + p["fx"] / 100) == pytest.approx(1 + p["total"] / 100, abs=0.003)
    flat = etf.build(raw, TODAY, etf.Fx([("2000-01-01", 100.0)]))
    assert all(p["fx"] == 0.0 for p in flat["jpy"]["ret_parts"])                  # 為替が動かなければ、為替は0


def test_ret_parts_needs_enough_history():
    raw = raw_etf(price=100.0, quarterly=1.0, years=2)
    out = etf.build(raw, TODAY, etf.Fx(fx_rates()))
    assert [p["years"] for p in out["jpy"]["ret_parts"]] == [1]                     # 履歴が2年しかないので、3年・5年は出ない


def test_dataset_fx_carries_the_level_and_the_sample_has_it(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ETF_DATA_PATH", tmp_path / "etfs.json")
    etf.main()
    out = json.loads((tmp_path / "etfs.json").read_text())
    assert {"pair", "date", "rate", "years", "avg", "min", "max", "percentile", "dev_pct", "chg_1y", "chart"} <= set(out["fx"])
    assert all(e["jpy"]["ret_parts"] for e in out["etfs"])


def test_run_writes_fx_caches_it_and_survives_a_fx_failure(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    f, _ = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f)
    monkeypatch.setattr(etf, "fetch_fx_retry", lambda *a, **k: fx_rates(end=TODAY.isoformat()))
    etf.run(refresh=True, today=TODAY)
    out = json.loads(config.ETF_DATA_PATH.read_text())
    assert out["fx"]["pair"] == "USDJPY" and out["fx"]["date"] == TODAY.isoformat() and out["etfs"][0]["jpy"]["ret_1y"] is not None
    # 2回目: 為替も保存済みを使う(取り直さない)
    monkeypatch.setattr(etf, "fetch_fx_retry", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no refetch")))
    assert etf.run(refresh=False, today=TODAY) is False
    assert json.loads(config.ETF_DATA_PATH.read_text())["fx"]["rate"] == out["fx"]["rate"]
    # 為替が取れなければ、円の欄だけなくして、ETFの出力は続ける
    config.ETF_RAW_PATH.unlink()
    monkeypatch.setattr(etf, "fetch_fx_retry", lambda *a, **k: None)
    etf.run(refresh=True, today=TODAY)
    out = json.loads(config.ETF_DATA_PATH.read_text())
    assert out["fx"] is None and out["etfs"][0]["jpy"] is None and len(out["etfs"]) > 0


def test_a_cache_saved_before_fx_existed_gets_fx_added(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    f, _ = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f)
    etf.run(refresh=True, today=TODAY)                       # 為替なしのキャッシュ(これまでの形)
    monkeypatch.setattr(etf, "fetch_fx_retry", lambda *a, **k: fx_rates(end=TODAY.isoformat()))
    assert etf.run(refresh=False, today=TODAY) is True       # 為替だけ取って、キャッシュを保存し直す
    assert json.loads(config.ETF_DATA_PATH.read_text())["fx"] is not None


def vix_series(start=15.0, end="2026-12-08", days=4000, step=0.01):
    d0 = date.fromisoformat(end) - timedelta(days=days)
    return [((d0 + timedelta(days=i)).isoformat(), round(start + step * i, 2)) for i in range(days + 1) if (d0 + timedelta(days=i)).weekday() < 5]


def test_vix_info_places_the_latest_vix_in_the_history():
    up = etf.vix_info(vix_series(15.0))                                     # ずっと上がり続けた(最新が、期間中の最高)
    assert up["percentile"] == 100 and up["value"] == up["max"] and up["chg_1y"] > 0 and up["code"] == "^VIX"
    down = etf.vix_info([(d, 60.0 - (v - 15.0)) for d, v in vix_series(15.0)])    # ずっと下がり続けた(最新が、期間中の最低)
    assert down["percentile"] <= 1 and down["value"] == down["min"] and down["chg_1y"] < 0
    assert up["chart"][0][0] == vix_series()[0][0] and up["chart"][-1][0] == vix_series()[-1][0]
    assert etf.vix_info(vix_series(15.0, days=100))["chg_1y"] is None       # 1年分の履歴がなければ、1年前との差は出さない
    assert etf.vix_info(None) is None and etf.vix_info([]) is None


def test_run_writes_vix_caches_it_and_survives_a_vix_failure(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    f, _ = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f)
    monkeypatch.setattr(etf, "fetch_vix_retry", lambda *a, **k: vix_series(end=TODAY.isoformat()))
    etf.run(refresh=True, today=TODAY)
    out = json.loads(config.ETF_DATA_PATH.read_text())
    assert out["vix"]["date"] == TODAY.isoformat() and out["vix"]["percentile"] == 100
    # 2回目: VIXも保存済みを使う(取り直さない)
    monkeypatch.setattr(etf, "fetch_vix_retry", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no refetch")))
    assert etf.run(refresh=False, today=TODAY) is False
    assert json.loads(config.ETF_DATA_PATH.read_text())["vix"]["value"] == out["vix"]["value"]
    # VIXが取れなければ、VIXの欄だけなくして、ETFの出力は続ける
    config.ETF_RAW_PATH.unlink()
    monkeypatch.setattr(etf, "fetch_vix_retry", lambda *a, **k: None)
    etf.run(refresh=True, today=TODAY)
    out = json.loads(config.ETF_DATA_PATH.read_text())
    assert out["vix"] is None and len(out["etfs"]) > 0


def test_a_cache_saved_before_vix_existed_gets_vix_added(monkeypatch):
    monkeypatch.setattr(etf.time, "sleep", lambda s: None)
    f, _ = fake_fetch()
    monkeypatch.setattr(etf, "fetch_retry", f)
    etf.run(refresh=True, today=TODAY)                       # VIXなしのキャッシュ(これまでの形)
    monkeypatch.setattr(etf, "fetch_vix_retry", lambda *a, **k: vix_series(end=TODAY.isoformat()))
    assert etf.run(refresh=False, today=TODAY) is True       # VIXだけ取って、キャッシュを保存し直す
    assert json.loads(config.ETF_DATA_PATH.read_text())["vix"] is not None


def test_the_sample_has_vix(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ETF_DATA_PATH", tmp_path / "etfs.json")
    etf.main()
    out = json.loads((tmp_path / "etfs.json").read_text())
    assert {"code", "date", "value", "years", "avg", "median", "min", "max", "percentile", "chg_1y", "chart"} <= set(out["vix"])
    assert 10 <= out["vix"]["min"] <= out["vix"]["max"] <= 60


def test_new_etfs_are_configured():
    syms = {e["symbol"] for e in config.load_etfs()["etfs"]}
    assert {"PFFD", "AGG", "EDV"} <= syms


# ---------- 金(分配金なし) ----------

def test_gold_etfs_without_distributions_build_without_yield(tmp_path):
    raw = raw_etf(price=100.0)
    raw["dividends"] = []
    m = etf.build(raw, TODAY)["metrics"]
    assert m["yield"] is None and m["buy_yield"] is None and m["div_cagr_5y"] is None and m["payments_12m"] == 0
    assert etf.build(raw, TODAY)["annual_dividends"] == [] and m["ret_1y"] is not None


def test_gold_group_is_configured_and_sample_has_no_distributions(monkeypatch):
    cfg = config.load_etfs()
    gold = [e["symbol"] for e in cfg["etfs"] if e["group"] == "金(ゴールド)"]
    assert {"GLD", "IAU", "GLDM", "SGOL"} <= set(gold)
    assert "金(ゴールド)" in [g["name"] for g in cfg["groups"]]
    etf.main()
    out = {e["symbol"]: e for e in json.loads(config.ETF_DATA_PATH.read_text())["etfs"]}
    assert out["GLD"]["annual_dividends"] == [] and out["GLD"]["metrics"]["yield"] is None
    assert out["VYM"]["metrics"]["yield"] is not None


def test_technical_goes_to_a_file_per_symbol_not_to_the_list(tmp_path):
    out = etf.build(raw_etf(price=100.0), TODAY, FlatFx())
    config.write_etf_dataset([out], TODAY, sample=False, failed=[], groups=[])
    lst = json.loads(config.ETF_DATA_PATH.read_text())["etfs"][0]
    assert "technical" not in lst and "technical" not in lst["jpy"]            # 一覧には、入れない(ETFのタブを、軽く保つ)
    files = sorted(p.name for p in (config.ETF_DATA_PATH.parent / "etf-tech").glob("*.json"))
    assert files == [f"{out['symbol']}.json"]
    body = json.loads((config.ETF_DATA_PATH.parent / "etf-tech" / files[0]).read_text())
    assert body["base"] == out["technical"] and body["jpy"] == out["jpy"]["technical"]
    # 置き直すと、外れた銘柄のファイルは消える
    config.write_etf_dataset([], TODAY, sample=False, failed=[], groups=[])
    assert list((config.ETF_DATA_PATH.parent / "etf-tech").glob("*.json")) == []


def test_yield_history_goes_to_a_file_per_symbol_not_to_the_list(tmp_path):
    out = etf.build(raw_etf(price=100.0), TODAY, FlatFx())
    config.write_etf_dataset([out], TODAY, sample=False, failed=[], groups=[])
    lst = json.loads(config.ETF_DATA_PATH.read_text())["etfs"][0]
    assert "yield_history" not in lst and "yield_history" not in lst["jpy"]     # 一覧には、入れない(約2,500点×2は、重い)
    assert lst["metrics"]["yield_avg"] == out["metrics"]["yield_avg"] and lst["jpy"]["yield_avg"] == out["jpy"]["yield_avg"]   # 平均・目安などは、一覧に残る
    d = config.ETF_DATA_PATH.parent / "etf-yield"
    assert sorted(p.name for p in d.glob("*.json")) == [f"{out['symbol']}.json"]
    body = json.loads((d / f"{out['symbol']}.json").read_text())
    assert [[a, b] for a, b in zip(body["d"], body["u"])] == [list(p) for p in out["yield_history"]]
    assert "dj" not in body and [[a, b] for a, b in zip(body["d"], body["j"])] == [list(p) for p in out["jpy"]["yield_history"]]   # 日付は共通
    assert 480 <= len(body["d"]) <= 540                                         # 週ごと(約520点)
    # 置き直すと、外れた銘柄のファイルは消える
    config.write_etf_dataset([], TODAY, sample=False, failed=[], groups=[])
    assert list(d.glob("*.json")) == []


def test_yield_file_keeps_separate_yen_dates_when_they_differ():
    from pipeline.config import split_yield
    import tempfile, pathlib
    e = {"symbol": "X", "yield_history": [["2026-01-02", 1.0], ["2026-01-05", 2.0]], "jpy": {"yield_history": [["2026-01-05", 2.5]], "yield_avg": 1}}
    with tempfile.TemporaryDirectory() as t:
        lite = split_yield([e], "symbol", pathlib.Path(t))
        body = json.loads((pathlib.Path(t) / "X.json").read_text())
    assert body == {"d": ["2026-01-02", "2026-01-05"], "u": [1.0, 2.0], "dj": ["2026-01-05"], "j": [2.5]}
    assert "yield_history" not in lite[0] and lite[0]["jpy"] == {"yield_avg": 1}


STOCK_META = {"symbol": "KO", "name": "コカ・コーラ", "group": "個別株(定番の高配当・増配)", "kind": "stock"}
STOCK_INFO = {"sector": "Consumer Defensive", "industry": "Beverages - Non-Alcoholic", "marketCap": 3.0e11, "trailingPE": 24.567, "priceToBook": 11.234,
              "returnOnEquity": 0.4123, "payoutRatio": 0.6789, "trailingEps": 2.9, "dividendRate": 1.94, "fiveYearAvgDividendYield": 3.12,
              "longBusinessSummary": "The Coca-Cola Company makes beverages."}


def test_stock_build_adds_company_fields_and_keeps_the_etf_metrics():
    raw = {**raw_etf(grow=0.05, info=STOCK_INFO), "meta": STOCK_META}
    out = etf.build(raw, TODAY)
    assert out["kind"] == "stock" and out["sector"] == "生活必需品" and out["industry_en"] == "Beverages - Non-Alcoholic"
    assert out["company"] == {"market_cap": 3.0e11, "per": 24.6, "pbr": 11.23, "roe": 41.2, "payout": 67.9, "eps": 2.9, "fwd_dps": 1.94, "yield5y_avg": 3.12}
    assert out["description"].startswith("The Coca-Cola")                     # ファンドの説明が無いので、会社の説明
    assert out["metrics"]["increase_years"] >= 8 and out["metrics"]["yield"]


def test_etf_build_has_no_stock_fields():
    out = etf.build(raw_etf(grow=0.05), TODAY)
    assert out["kind"] is None and "company" not in out and "sector" not in out


def test_stock_company_fields_are_none_when_yahoo_has_nothing():
    raw = {**raw_etf(info={"sector": "Mystery"}), "meta": STOCK_META}
    out = etf.build(raw, TODAY)
    assert out["sector"] == "Mystery" and all(v is None for v in out["company"].values())


def test_fetch_retry_uses_stock_keys_and_skips_fund_data_only_for_stocks(monkeypatch):
    seen = []
    monkeypatch.setattr(etf, "fetch", lambda symbol, meta, **kw: seen.append((symbol, kw)) or {"symbol": symbol})
    etf.fetch_retry("KO", STOCK_META)
    etf.fetch_retry("VYM", {"symbol": "VYM", "group": "高配当"})
    assert seen[0][1] == {"info_keys": etf.STOCK_INFO_KEYS, "with_fund": False} and seen[1][1] == {}


def test_configured_us_stocks_are_marked_and_unique():
    cfg = config.load_etfs()
    stocks = [e for e in cfg["etfs"] if e.get("kind") == "stock"]
    assert len(stocks) >= 50 and {"KO", "T", "VZ", "NVDA", "NDAQ"} <= {e["symbol"] for e in stocks}
    syms = [e["symbol"] for e in cfg["etfs"]]
    assert len(syms) == len(set(syms))
    assert {e["group"] for e in stocks} <= {g["name"] for g in cfg["groups"]}


def test_full_year_dividends_normalizes_a_year_with_one_extra_payment():
    """支払日のずれで5回払った年の翌年が、減配に見えてはいけない(KO・PGで起きた)。"""
    divs = []
    for y in range(2015, 2024):
        n = 5 if y == 2019 else 4
        months = [1, 4, 7, 10, 12][:n]
        for m in months:
            divs.append((f"{y}-{m:02d}-15", 1.0 + (y - 2015) * 0.1))
    today = date(2024, 6, 1)
    annual = etf.full_year_dividends(divs, today)
    from pipeline.metrics import streaks
    inc, nocut = streaks(annual)
    assert inc >= 8 and nocut >= 8, (inc, nocut, annual)


def test_yen_ttm_uses_the_same_12_month_window_as_the_dollar_ttm():
    """株価の最終日が today より数日前のとき、その間に払われた分配が、円建てだけ抜けてはいけない(VYMで1回分が欠けた)。"""
    raw = raw_etf(price=100.0, quarterly=1.0)
    last = TODAY - timedelta(days=3)                                            # 株価の最終日(月曜)
    raw["prices"] = [p for p in raw["prices"] if p[0] <= last.isoformat()]
    gap = (last - timedelta(days=364)).isoformat()                              # 窓の、いちばん古い日(株価の日から数えると入り、today から数えると外れる)
    raw["dividends"] = sorted(raw["dividends"] + [(gap, 0.5)])
    out = etf.build(raw, TODAY, etf.Fx([("2000-01-01", 100.0)]))
    from pipeline.metrics import ttm_at
    assert out["metrics"]["ttm_dividend"] == pytest.approx(ttm_at(raw["dividends"], last))      # 株価の最終日(today ではない)を基準にした窓
    assert out["jpy"]["ttm_dividend"] == pytest.approx(out["metrics"]["ttm_dividend"] * 100, rel=1e-3)


def test_build_adds_yen_yield_history_from_the_fx_of_each_day_over_the_same_months():
    raw = raw_etf(price=100.0, quarterly=1.0)
    flat = etf.build(raw, TODAY, etf.Fx([("2000-01-01", 100.0)]))
    usd = dict(flat["yield_history"])
    yen = dict(flat["jpy"]["yield_history"])
    assert list(yen) == list(usd)                                              # 同じ月(ドル建てと同じ期間)
    assert all(yen[k] == pytest.approx(usd[k], rel=1e-3) for k in usd)          # 為替が動かなければ、円でもドルでも同じ
    weak = etf.build(raw, TODAY, etf.Fx(fx_rates()))                           # 円安が進んだ(100円→140円)
    wy = dict(weak["jpy"]["yield_history"])
    assert list(wy) == list(usd)
    assert wy[max(wy)] < usd[max(usd)]                                         # 分配金を受け取った日より、月末のほうが円安 → 円建ての利回りは、低い
    j = weak["jpy"]
    assert j["yield_avg"] and j["yield_dev"] is not None and j["buy_yield"] and j["buy_price"]      # 平均・偏差値・目安も、円建てで出す
    assert j["yield_avg"] != weak["metrics"]["yield_avg"]


def test_us_yield_history_is_weekly_by_default_and_reit_stays_monthly():
    from pipeline import reit
    raw = raw_etf(price=100.0, quarterly=1.0)
    us = etf.build(raw, TODAY, etf.Fx(fx_rates()))
    n_us, n_yen = len(us["yield_history"]), len(us["jpy"]["yield_history"])
    assert 480 <= n_us <= 540 and n_yen == n_us                               # 10年で約520点(週ごと)。円建ても、同じ日付
    assert 2400 <= len(etf.build(raw, TODAY, etf.Fx(fx_rates()), yield_freq="day")["yield_history"]) <= 2650   # 営業日ごと(約2,500点)にもできる(使っていない)
    assert us["yield_history"][0][1] == pytest.approx(4.0, abs=1.01)          # 設立1年目も、外さずに含める(外す処理は、使わない)
    assert [d for d, _ in us["jpy"]["yield_history"]] == [d for d, _ in us["yield_history"]]
    assert us["metrics"]["yield_years"] == 10 and us["metrics"]["buy_yield"] is not None
    monthly = etf.build(raw, TODAY, yield_freq="month")
    assert 115 <= len(monthly["yield_history"]) <= 125                         # 月末ごと(J-REITは、こちら)
    short = {**raw, "prices": [p for p in raw["prices"] if p[0] >= "2025-06-01"], "dividends": [d for d in raw["dividends"] if d[0] >= "2025-06-01"]}
    s = etf.build(short, TODAY)
    assert s["metrics"]["buy_yield"] is None and s["metrics"]["yield_years"] is None      # 日ごとでも、2年(504点)に満たなければ、目安・平均の期間は出さない
