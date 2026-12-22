import gzip
import json
import re
from datetime import date, timedelta

import pytest

from pipeline import config, fetch, rawcache, sample
from pipeline.metrics import build

TODAY = date(2026, 12, 9)


def freeze_today(monkeypatch, d):
    """今日の日付を固定する。fetch だけでなく、保存済みの生データの期限(rawcache.load の date.today())も固定する。
    固定しないと、テストの TODAY から7日たった日に、実際の今日だけが進んで、キャッシュが「古すぎる」と判定され、テストが落ちる。"""
    fake = type("D", (date,), {"today": staticmethod(lambda: d)})
    monkeypatch.setattr(fetch, "date", fake)
    monkeypatch.setattr(rawcache, "date", fake)


def rec(code, watch=True, **tk):
    raw = sample.gen(code, "旧方針", TODAY, name="旧名称")
    return {"tk": {"code": code, "watch": watch, **tk}, "raw": raw}


# ---------- 保存と読み込み ----------
def test_roundtrip_keeps_build_result_identical(tmp_path):
    """JSONを通す(タプルがリストになる)と計算結果が変わらないこと。生データを保存して使い回す前提の確認。"""
    p = tmp_path / "raw.json.gz"
    r = rec("8058")
    assert rawcache.save(p, [r], ["9999"], TODAY)
    back = rawcache.load(p, today=TODAY)
    assert back["fetched_on"] == TODAY and back["failed"] == ["9999"]
    dump = lambda stock: json.dumps(stock, ensure_ascii=False, sort_keys=True)   # 出力はJSONで書き出すので、その形で比べる
    assert dump(build(back["records"][0]["raw"], TODAY)) == dump(build(r["raw"], TODAY))


def test_load_returns_none_when_unusable(tmp_path):
    p = tmp_path / "raw.json.gz"
    assert rawcache.load(p) is None                                              # ない
    p.write_bytes(b"not gzip")
    assert rawcache.load(p) is None                                              # 壊れている
    with gzip.open(p, "wt") as f:
        json.dump({"version": rawcache.RAW_VERSION + 1, "fetched_on": TODAY.isoformat(), "records": []}, f)
    assert rawcache.load(p, today=TODAY) is None                                 # 形式のバージョンが違う
    rawcache.save(p, [rec("8058")], [], TODAY - timedelta(days=rawcache.MAX_AGE_DAYS + 1))
    assert rawcache.load(p, today=TODAY) is None                                 # 古すぎる
    rawcache.save(p, [rec("8058")], [], TODAY - timedelta(days=rawcache.MAX_AGE_DAYS))
    assert rawcache.load(p, today=TODAY) is not None                             # 期限ちょうどは使える


def test_save_failure_does_not_raise(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert rawcache.save(blocker / "raw.json.gz", [rec("8058")], [], TODAY) is False   # 親がファイルで作れない


# ---------- 保存済みデータを今の tickers.json に合わせる ----------
def test_reuse_raw_applies_watchlist_changes():
    cache = {"fetched_on": TODAY, "failed": [], "records": [
        rec("1111", policy="旧"), rec("2222"),                       # 2222 は tickers.json から外された
        rec("3333", watch=False, reason="高利回り"), rec("4444", watch=False, reason="優良"),   # 4444 は新たにウォッチ入り
    ]}
    watch = [{"code": "1111", "name": "新名称", "policy": "新方針"}, {"code": "4444", "name": "優良株"},
             {"code": "5555", "name": "追加銘柄"}]
    records, missing = fetch.reuse_raw(cache, watch)
    codes = [r["tk"]["code"] for r in records]
    assert codes == ["1111", "4444", "3333"]                      # 外した2222は除く。ウォッチ入りした4444は二重にしない
    assert [t["code"] for t in missing] == ["5555"] and missing[0]["watch"] is True   # 新規は取得が必要
    assert records[0]["tk"]["policy"] == "新方針" and records[1]["tk"]["watch"] is True


def test_with_current_meta_overrides_edited_fields_only():
    r = rec("1111", name="新名称", policy="新方針", style="ディフェンシブ")
    out = fetch.with_current_meta(r)
    assert out["name"] == "新名称" and out["policy"] == "新方針" and out["style"] == "ディフェンシブ"
    assert out["sector"] == r["raw"]["sector"] and out["prices"] == r["raw"]["prices"]   # 取得した値はそのまま
    assert r["raw"]["policy"] == "旧方針"                          # 元のデータは変更しない
    plain = fetch.with_current_meta({"tk": {"code": "8058"}, "raw": {**r["raw"], "name": "取得時の名称"}})
    assert plain["name"] == "取得時の名称" and plain["style"] is None


def test_with_current_meta_carries_policy_fields_from_tickers():
    r = rec("1111", policy="旧方針")
    r["raw"]["policy_type"] = "累進配当"                          # 保存済みの生データに、古い種類が残っていても
    r["tk"].update({"policy": "新方針", "policy_type": "DOE目標", "policy_target": "DOE3%", "policy_source": "https://example.com/ir",
                    "policy_checked": "2026-12-18"})
    out = fetch.with_current_meta(r)
    assert (out["policy_type"], out["policy_target"], out["policy_source"], out["policy_checked"]) == (
        "DOE目標", "DOE3%", "https://example.com/ir", "2026-12-18")        # 今の tickers.json が優先
    gone = fetch.with_current_meta({"tk": {"code": "1111"}, "raw": dict(r["raw"])})
    assert "policy_type" not in gone                               # tickers.json から消した項目は、残さない


def test_resolve_mode():
    assert fetch.resolve_mode("reuse") == "reuse" and fetch.resolve_mode(" REUSE ") == "reuse"
    assert fetch.resolve_mode("refresh") == "refresh"
    assert fetch.resolve_mode("") == "refresh" and fetch.resolve_mode("x") == "refresh"   # 手元の実行は最新を取る


def test_set_output_writes_only_on_actions(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    fetch.set_output(save_cache=True)                                # 何も起きない
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    fetch.set_output(save_cache=True)
    assert out.read_text() == "save_cache=true\n"


# ---------- main の流れ(ネットワークには接続しない) ----------
@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_PATH", tmp_path / "stocks.json")
    monkeypatch.setattr(fetch, "RAW_PATH", tmp_path / "cache" / "raw.json.gz")
    monkeypatch.setattr(fetch, "write_dataset", lambda *a, **k: config.write_dataset(*a, **k))
    monkeypatch.setattr(fetch, "load_screening", lambda: {"use_mock": False, "quality": None})
    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    freeze_today(monkeypatch, TODAY)
    monkeypatch.delenv("USE_MOCK", raising=False)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "gh_out"))
    return tmp_path


def fake_fetch(monkeypatch, tickers, log):
    def fetch_raw(tk):
        log.append(tk["code"])
        return sample.gen(tk["code"], tk.get("policy", ""), TODAY, name=tk.get("name"))
    monkeypatch.setattr(fetch, "candidates", lambda: [dict(t, watch=True) for t in tickers])
    monkeypatch.setattr(fetch, "fetch_raw", fetch_raw)


def read(env):
    return json.loads((env / "stocks.json").read_text())


def test_full_fetch_saves_cache_then_reuse_skips_network(env, monkeypatch):
    tickers = [{"code": "8058", "name": "三菱商事", "policy": "方針A"}, {"code": "9433", "name": "KDDI"}]
    log = []
    fake_fetch(monkeypatch, tickers, log)
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    assert log == ["8058", "9433"] and (env / "cache" / "raw.json.gz").exists()
    assert "save_cache=true" in (env / "gh_out").read_text()
    first = read(env)

    # 2回目: 配当方針と銘柄名を編集して reuse。取得は1回もしない
    log.clear()
    monkeypatch.setattr(fetch, "load_tickers", lambda: [
        {"code": "8058", "name": "三菱商事(改)", "policy": "方針B"}, {"code": "9433", "name": "KDDI", "style": "ディフェンシブ"}])
    monkeypatch.setenv("FETCH_MODE", "reuse")
    (env / "gh_out").write_text("")
    fetch.main()
    assert log == [] and "save_cache=false" in (env / "gh_out").read_text()
    second = read(env)
    by = {s["code"]: s for s in second["stocks"]}
    assert by["8058"]["name"] == "三菱商事(改)" and by["8058"]["policy"] == "方針B"
    assert by["9433"]["style"] == "ディフェンシブ"
    assert second["generated"] == first["generated"] == TODAY.isoformat()        # 取得日のまま(今日の日付にしない)
    # 取得し終えた時刻(日本時間)も、取得したときのまま。再ビルドした時刻にしない
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\+09:00", first["generated_at"]) and second["generated_at"] == first["generated_at"]
    assert [s["metrics"]["price"] for s in second["stocks"]] == [s["metrics"]["price"] for s in first["stocks"]]


def test_reuse_fetches_only_newly_added_watch_tickers(env, monkeypatch):
    log = []
    fake_fetch(monkeypatch, [{"code": "8058"}, {"code": "9433"}], log)
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    log.clear()
    monkeypatch.setattr(fetch, "load_tickers", lambda: [{"code": "8058"}, {"code": "9433"}, {"code": "8031", "name": "三井物産"}])
    monkeypatch.setenv("FETCH_MODE", "reuse")
    (env / "gh_out").write_text("")
    fetch.main()
    assert log == ["8031"]                                                       # 追加した1銘柄だけ取得
    assert "save_cache=true" in (env / "gh_out").read_text()                      # 追加分を含めて保存し直す
    assert {s["code"] for s in read(env)["stocks"]} == {"8058", "9433", "8031"}


def test_reuse_without_cache_falls_back_to_full_fetch(env, monkeypatch):
    log = []
    fake_fetch(monkeypatch, [{"code": "8058"}], log)
    monkeypatch.setenv("FETCH_MODE", "reuse")
    fetch.main()
    assert log == ["8058"] and (env / "cache" / "raw.json.gz").exists()           # キャッシュがなければ全取得
    assert "save_cache=true" in (env / "gh_out").read_text()


def test_failed_tickers_are_remembered_and_reported(env, monkeypatch):
    def fetch_raw(tk):
        if tk["code"] == "9999":
            raise RuntimeError("boom")
        return sample.gen(tk["code"], "", TODAY)
    monkeypatch.setattr(fetch, "candidates", lambda: [{"code": "8058", "watch": True}, {"code": "9999", "watch": True}])
    monkeypatch.setattr(fetch, "fetch_raw", fetch_raw)
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    assert read(env)["failed"] == ["9999"]
    monkeypatch.setattr(fetch, "load_tickers", lambda: [{"code": "8058"}])
    monkeypatch.setenv("FETCH_MODE", "reuse")
    fetch.main()
    assert read(env)["failed"] == ["9999"]                                        # 失敗の記録は引き継ぐ


def test_reuse_does_not_retry_failed_tickers(env, monkeypatch):
    log = []

    def fetch_raw(tk):
        log.append(tk["code"])
        if tk["code"] == "9999":
            raise RuntimeError("boom")
        return sample.gen(tk["code"], "", TODAY)
    monkeypatch.setattr(fetch, "candidates", lambda: [{"code": "8058", "watch": True}, {"code": "9999", "watch": True}])
    monkeypatch.setattr(fetch, "fetch_raw", fetch_raw)
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    assert log == ["8058", "9999"]
    monkeypatch.setattr(fetch, "load_tickers", lambda: [{"code": "8058"}, {"code": "9999"}])   # 失敗した銘柄は、まだウォッチに入っている
    monkeypatch.setenv("FETCH_MODE", "reuse")
    for _ in range(2):
        log.clear()
        fetch.main()
        assert log == []                                                          # 再計算では取り直さない
        assert read(env)["failed"] == ["9999"]                                    # 失敗の記録は増えない(重複なし)
    monkeypatch.setenv("FETCH_MODE", "refresh")
    log.clear()
    fetch.main()
    assert "9999" in log                                                          # 定期取得(全取得)では、取り直す


def test_no_records_exits_without_overwriting(env, monkeypatch):
    monkeypatch.setattr(fetch, "candidates", lambda: [{"code": "9999", "watch": True}])
    monkeypatch.setattr(fetch, "fetch_raw", lambda tk: (_ for _ in ()).throw(RuntimeError("down")))
    monkeypatch.setenv("FETCH_MODE", "refresh")
    with pytest.raises(SystemExit):
        fetch.main()
    assert not (env / "stocks.json").exists()


# ---------- 株価が取れない銘柄は一覧に残さない ----------
class _EmptyTicker:
    def __init__(self, symbol):
        import pandas as pd
        self.history_df = pd.DataFrame({"Close": [], "Volume": []})

    def history(self, **kw):
        return self.history_df

    dividends = __import__("pandas").Series([], dtype=float)
    info = {}
    financials = balance_sheet = None


def test_fetch_raises_when_no_prices(monkeypatch):
    from pipeline import yahoo
    monkeypatch.setattr(yahoo.yf, "Ticker", _EmptyTicker)
    with pytest.raises(yahoo.NoDataError):
        yahoo.fetch("9613", "")


def test_fetch_retry_does_not_retry_no_data(monkeypatch):
    from pipeline import yahoo
    calls = []

    def boom(*a, **k):
        calls.append(1)
        raise yahoo.NoDataError("none")

    monkeypatch.setattr(yahoo, "fetch", boom)
    monkeypatch.setattr(yahoo.time, "sleep", lambda s: None)
    with pytest.raises(yahoo.NoDataError):
        yahoo.fetch_retry("9613", "", None, None)
    assert len(calls) == 1


def test_reuse_drops_cached_records_without_prices():
    empty = rec("1111")
    empty["raw"]["prices"] = []                       # 旧版で保存された、株価が空の記録
    auto_empty = rec("3333", watch=False, reason="高利回り")
    auto_empty["raw"]["prices"] = []
    cache = {"records": [empty, auto_empty, rec("2222")]}
    records, missing = fetch.reuse_raw(cache, [{"code": "1111"}, {"code": "2222"}])
    assert [r["tk"]["code"] for r in records] == ["2222"]      # 空の自動選定は使わない
    assert [t["code"] for t in missing] == ["1111"]            # 空のウォッチ銘柄は取り直す


def test_watchlist_has_no_known_delisted_codes():
    codes = {t["code"] for t in config.load_tickers()}
    assert not codes & {"8355", "9613"}                        # 上場廃止(静岡銀行→5831、NTTデータ)


# ---------- 差分の更新(update): 保存済みの生データに、株価・配当・info だけを足す ----------
def test_resolve_mode_accepts_update():
    assert fetch.resolve_mode("update") == "update" and fetch.resolve_mode(" UPDATE ") == "update"
    assert fetch.resolve_mode("reuse") == "reuse" and fetch.resolve_mode("refresh") == "refresh"
    assert fetch.resolve_mode("") == "refresh"


def test_rawcache_remembers_the_last_full_fetch_date(tmp_path):
    p = tmp_path / "raw.json.gz"
    rawcache.save(p, [rec("8058")], [], TODAY + timedelta(days=2), TODAY)                # 差分の更新: 取得日は進むが、全取得の日は変わらない
    back = rawcache.load(p, today=TODAY + timedelta(days=2))
    assert back["fetched_on"] == TODAY + timedelta(days=2) and back["full_on"] == TODAY
    rawcache.save(p, [rec("8058")], [], TODAY)                                           # 省略すると、取得日(全取得)
    assert rawcache.load(p, today=TODAY)["full_on"] == TODAY
    with gzip.open(p, "wt", encoding="utf-8") as f:                                      # full_on のない、古い保存
        json.dump({"version": rawcache.RAW_VERSION, "fetched_on": TODAY.isoformat(), "failed": [], "records": [rec("8058")]}, f)
    assert rawcache.load(p, today=TODAY)["full_on"] == TODAY


def set_today(monkeypatch, d):
    freeze_today(monkeypatch, d)


@pytest.fixture
def seeded(env, monkeypatch):
    """TODAY に、8058・9433 を全取得した状態(保存済みの生データあり)。log は、全部取り(fetch_raw)した銘柄"""
    log = []
    tickers = [{"code": "8058"}, {"code": "9433"}]
    fake_fetch(monkeypatch, tickers, log)
    monkeypatch.setattr(fetch, "load_tickers", lambda: tickers)   # 差分・再計算は、tickers.json との突き合わせで、足りない銘柄を取る
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    log.clear()
    (env / "gh_out").write_text("")
    monkeypatch.setenv("FETCH_MODE", "update")
    return env, log


def fake_light(monkeypatch, light_log, behave=None):
    def light_update(raw, today):
        light_log.append(raw["code"])
        if behave and raw["code"] in behave:
            raise behave[raw["code"]]
        return {**raw, "avg_turnover": 42.0}
    monkeypatch.setattr(fetch.yahoo, "light_update", light_update)


def test_update_runs_light_updates_only_and_keeps_the_full_fetch_date(seeded, monkeypatch):
    env, log = seeded
    light = []
    fake_light(monkeypatch, light)
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    assert light == ["8058", "9433"] and log == []                                      # 全部取り(fetch_raw)はしない
    assert "save_cache=true" in (env / "gh_out").read_text()                             # 記録が変わったので、保存し直す
    assert read(env)["generated"] == (TODAY + timedelta(days=1)).isoformat()             # 今日の更新として出す
    cache = rawcache.load(env / "cache" / "raw.json.gz", today=TODAY + timedelta(days=1))
    assert cache["fetched_on"] == TODAY + timedelta(days=1) and cache["full_on"] == TODAY
    assert all(r["raw"]["avg_turnover"] == 42.0 for r in cache["records"])


def test_update_refetches_fully_only_the_stocks_that_need_it(seeded, monkeypatch):
    env, log = seeded
    light = []
    fake_light(monkeypatch, light)
    monkeypatch.setattr(fetch.yahoo, "needs_full", lambda raw, today: raw["code"] == "9433")   # 9433 は、決算発表のあと
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    assert log == ["9433"] and light == ["8058"]


def test_update_refetches_fully_when_the_light_update_says_so(seeded, monkeypatch):
    """株式分割などで、差分では足りないとき(NeedFull)は、その銘柄だけ、全部取り直す"""
    env, log = seeded
    light = []
    fake_light(monkeypatch, light, {"8058": fetch.yahoo.NeedFull("株式分割があります")})
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    assert light == ["8058", "9433"] and log == ["8058"]
    assert {s["code"] for s in read(env)["stocks"]} == {"8058", "9433"}


def test_update_keeps_the_previous_data_when_a_stock_cannot_be_updated(seeded, monkeypatch):
    env, log = seeded
    fake_light(monkeypatch, [], {"8058": RuntimeError("timeout")})
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    assert {s["code"] for s in read(env)["stocks"]} == {"8058", "9433"}                  # 取れなかった銘柄も、前回のデータで残す
    assert read(env)["failed"] == []                                                     # 失敗には数えない(次の更新で、また試す)
    cache = rawcache.load(env / "cache" / "raw.json.gz", today=TODAY + timedelta(days=1))
    by = {r["tk"]["code"]: r["raw"] for r in cache["records"]}
    assert by["8058"]["avg_turnover"] != 42.0 and by["9433"]["avg_turnover"] == 42.0


def test_update_drops_a_delisted_stock_and_remembers_it_as_failed(seeded, monkeypatch):
    env, log = seeded
    fake_light(monkeypatch, [], {"9433": fetch.yahoo.NoDataError("9433: 株価が取得できません")})
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    out = read(env)
    assert [s["code"] for s in out["stocks"]] == ["8058"] and out["failed"] == ["9433"]


def test_update_does_not_retry_failed_tickers_but_fetches_newly_added_ones(seeded, monkeypatch):
    env, log = seeded
    light = []
    fake_light(monkeypatch, light)
    monkeypatch.setattr(fetch, "load_tickers", lambda: [{"code": "8058"}, {"code": "9433"}, {"code": "8031", "name": "三井物産"}])
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    assert light == ["8058", "9433"] and log == ["8031"]                                 # 新しく足した銘柄は、全部取る(差分の元がない)
    assert {s["code"] for s in read(env)["stocks"]} == {"8058", "9433", "8031"}


def test_update_becomes_a_full_refresh_after_five_days(seeded, monkeypatch):
    """週1回ほどは、全銘柄を取り直す(決算・自動選定の入れ替え)。前の全取得から5日(暦日)たつと、update でも全取得"""
    env, log = seeded
    light = []
    fake_light(monkeypatch, light)
    set_today(monkeypatch, TODAY + timedelta(days=fetch.FULL_REFRESH_DAYS - 1))
    fetch.main()
    assert log == [] and len(light) == 2                                                 # 4日目までは、差分
    set_today(monkeypatch, TODAY + timedelta(days=fetch.FULL_REFRESH_DAYS))
    light.clear()
    fetch.main()
    assert sorted(log) == ["8058", "9433"] and light == []                                # 5日目は、全取得
    assert rawcache.load(env / "cache" / "raw.json.gz", today=TODAY + timedelta(days=5))["full_on"] == TODAY + timedelta(days=5)


def test_update_without_a_cache_falls_back_to_a_full_fetch(env, monkeypatch):
    log = []
    fake_fetch(monkeypatch, [{"code": "8058"}], log)
    fake_light(monkeypatch, [])
    monkeypatch.setenv("FETCH_MODE", "update")
    fetch.main()
    assert log == ["8058"] and (env / "cache" / "raw.json.gz").exists()
    assert rawcache.load(env / "cache" / "raw.json.gz", today=TODAY)["full_on"] == TODAY


def test_etf_and_reit_are_fully_fetched_in_update_mode(monkeypatch):
    """ETF・J-REITは少ない(約100本)ので、差分の更新のときも、全部取る。再計算(reuse)のときだけ、取らない"""
    seen = {}
    monkeypatch.undo()
    monkeypatch.setattr(fetch.etf, "run", lambda refresh: seen.setdefault("etf", refresh))
    monkeypatch.setattr(fetch.reit, "run", lambda refresh: seen.setdefault("reit", refresh))
    for mode, want in (("update", True), ("refresh", True), ("reuse", False)):
        seen.clear()
        monkeypatch.setenv("FETCH_MODE", mode)
        fetch.run_etf(), fetch.run_reit()
        assert seen == {"etf": want, "reit": want}, mode


def test_update_waits_a_quarter_of_the_delay_for_light_updates_only(seeded, monkeypatch):
    """差分の更新は、リクエストが全取得の約4分の1。差分で済んだ銘柄だけ、待ちを短くする(全部取り直した銘柄は、そのまま)"""
    env, log = seeded
    fake_light(monkeypatch, [])
    monkeypatch.setattr(fetch.yahoo, "needs_full", lambda raw, today: raw["code"] == "9433")
    monkeypatch.setenv("FETCH_WORKERS", "1")
    monkeypatch.setenv("FETCH_DELAY", "4.0")
    sleeps = []
    monkeypatch.setattr(fetch.parallel.time, "sleep", lambda s: sleeps.append(s))
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()
    assert sleeps.count(1.0) == 1 and sleeps.count(4.0) >= 1          # 8058(差分) は 4.0×0.25、9433(全部取り直し) は 4.0
    assert fetch.LIGHT_DELAY_SCALE == 0.25


def test_reuse_from_old_cache_without_time_keeps_none(env, monkeypatch):
    """取得した時刻を持たない古い保存の生データを使うだけなら、時刻は None(画面は日付だけを出す)。再ビルドした時刻を、取得した時刻として出さない"""
    tickers = [{"code": "8058", "name": "三菱商事"}]
    fake_fetch(monkeypatch, tickers, [])
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    path = env / "cache" / "raw.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    data.pop("fetched_at")
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f)
    monkeypatch.setattr(fetch, "load_tickers", lambda: tickers)   # ウォッチ銘柄が増えていない(新しく取得する銘柄はない)
    monkeypatch.setenv("FETCH_MODE", "reuse")
    fetch.main()
    assert read(env)["generated_at"] is None


def test_company_forecast_file_feeds_this_years_dividend_estimate(env, monkeypatch):
    """会社予想(dividend_forecast.json)が、今期の見込みに使われる。ファイルのない銘柄は、推定のまま"""
    tickers = [{"code": "8058", "name": "三菱商事"}, {"code": "9433", "name": "KDDI"}]
    fake_fetch(monkeypatch, tickers, [])
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()
    base = {s["code"]: s for s in read(env)["stocks"]}
    label = str(date.fromisoformat(read(env)["generated"]).year + (1 if date.fromisoformat(read(env)["generated"]).month > base["8058"]["metrics"]["fy_month"] else 0))
    assert base["8058"]["metrics"]["est_src"] == "estimate"
    m0 = base["8058"]["metrics"]
    annual = round(max(m0["fy_dividend"] or 0, m0["ttm_dividend"] or 0) * 1.3, 1)      # 前期・直近12か月の1.3倍(2.5倍未満なので、会社予想として使われる)
    assert annual > 0
    fetch.FORECAST_PATH.write_text(json.dumps({"items": {"8058": {label: {"annual": annual, "interim": 10.0, "year_end": annual - 10.0, "t": "2026-11-13", "id": "1", "doc": "決算短信"}}}, "seen": {}}))
    fetch.main()
    got = {s["code"]: s for s in read(env)["stocks"]}
    assert got["8058"]["metrics"]["est_src"] == "company" and got["8058"]["metrics"]["est_dividend"] == annual
    assert got["9433"]["metrics"]["est_src"] == "estimate"
    d = json.loads((env / "stock" / "8058.json").read_text())
    assert d["dividend_est"]["source"] == "company" and d["dividend_est"]["forecast"]["annual"] == annual


def test_forecast_is_fetched_by_update_and_refresh_but_not_by_reuse(seeded, monkeypatch):
    """main への反映のたびに走る reuse は、保存済みのデータで計算し直すだけ。会社予想の取り込み(通信)は、しない"""
    from pipeline import forecast
    env, log = seeded                                   # 全取得(refresh)のあと、update に切り替えた状態
    calls = []
    monkeypatch.setattr(forecast, "update", lambda *a, **k: calls.append(1) or {})
    fake_light(monkeypatch, [])
    set_today(monkeypatch, TODAY + timedelta(days=1))
    fetch.main()                                        # update
    assert calls == [1]
    monkeypatch.setenv("FETCH_MODE", "reuse")
    fetch.main()
    assert calls == [1]                                 # reuse では、増えない
    monkeypatch.setenv("FETCH_MODE", "refresh")
    fetch.main()                                        # refresh(全取得)
    assert calls == [1, 1]
