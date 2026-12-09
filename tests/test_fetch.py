from pipeline.fetch import apply_limit, resolve_limit


def watch(n):
    return [{"code": f"W{i}", "watch": True} for i in range(n)]


def picked(reason, n):
    return [{"code": f"{reason[0]}{i}", "reason": reason} for i in range(n)]


def test_resolve_limit_from_config_and_env():
    assert resolve_limit({"fetch_limit": 10}, env="") == 10          # 環境変数が空なら設定に従う
    assert resolve_limit({"fetch_limit": 10}, env="25") == 25        # 環境変数が優先
    assert resolve_limit({"fetch_limit": 10}, env="0") is None       # 0 は制限なし(設定を上書き)
    assert resolve_limit({"fetch_limit": None}, env="") is None
    assert resolve_limit({}, env="") is None
    assert resolve_limit({"fetch_limit": 0}, env="") is None


def test_resolve_limit_ignores_bad_values():
    assert resolve_limit({"fetch_limit": "abc"}, env="") is None
    assert resolve_limit({"fetch_limit": 10}, env="x") is None
    assert resolve_limit({"fetch_limit": -3}, env="") is None


def test_resolve_limit_reads_environment(monkeypatch):
    monkeypatch.setenv("FETCH_LIMIT", "7")
    assert resolve_limit({"fetch_limit": 10}) == 7
    monkeypatch.delenv("FETCH_LIMIT")
    assert resolve_limit({"fetch_limit": 10}) == 10


def test_apply_limit_splits_watch_and_screened_and_mixes_reasons():
    tickers = watch(20) + picked("高利回り", 20) + picked("優良", 20)
    out = apply_limit(tickers, 10)
    assert len(out) == 10 and sum(t.get("watch", False) for t in out) == 5
    reasons = [t["reason"] for t in out if not t.get("watch")]
    assert reasons == ["高利回り", "優良", "高利回り", "優良", "高利回り"]   # 枠を交互に混ぜる


def test_apply_limit_fills_from_other_side_when_short():
    assert len(apply_limit(watch(20) + picked("高利回り", 2), 10)) == 10      # 自動選定が少なければウォッチで埋める
    out = apply_limit(watch(2) + picked("高利回り", 20), 10)
    assert len(out) == 10 and sum(t.get("watch", False) for t in out) == 2    # ウォッチが少なければ自動選定で埋める
    assert len(apply_limit(watch(3), 10)) == 3                                  # 候補が上限より少なければそのまま
    assert apply_limit([], 10) == []
