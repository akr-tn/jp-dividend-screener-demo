import numpy as np
import pandas as pd

from pipeline import backtest as bt

END = pd.Timestamp("2025-12-31")


def frames(n=30, seed=1):
    """合成データ: 20年分の営業日。半数は、途中で減配する。"""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2005-01-03", END)
    out = {}
    for k in range(n):
        close = 1000 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(idx))))
        div = pd.Series(0.0, index=idx)
        base = close[0] * 0.012   # 半期ごとの配当
        for y in range(2005, 2026):
            amt = base * (1.04 ** (y - 2005))
            if k % 2 and y in (2012, 2020):
                amt *= 0.5   # 減配する銘柄
            for m in (3, 9):
                pos = idx.searchsorted(pd.Timestamp(y, m, 20))
                if pos < len(idx):
                    div.iloc[pos] = amt
        out[f"{1300 + k}"] = pd.DataFrame({"Close": close, "Volume": rng.integers(5e5, 2e6, len(idx)).astype(float), "Dividends": div.values}, index=idx)
    return out


def test_rebalance_dates():
    ds = bt.rebalance_dates("2005-01-01", END)
    assert ds[0] == pd.Timestamp("2016-06-30") and ds[-1] == pd.Timestamp("2024-12-31")
    assert len(ds) == 18 and all(d.month in (6, 12) for d in ds)


def test_rows_have_features_and_forward_returns():
    fr = frames(1)
    rows = bt.stock_rows("1300", fr["1300"], bt.rebalance_dates("2005-01-01", END), with_score=True)
    df = pd.DataFrame(rows)
    assert len(df) == 18
    assert {"yield", "ypct", "nocut", "inc", "dev200", "dd52", "vol", "turnover", "score", "fwd1", "fwd3"} <= set(df.columns)
    assert df["yield"].between(0.1, 20).all()
    assert df["fwd1"].notna().all()
    assert df["fwd3"].notna().sum() == 18 - 4   # 最後の4時点(2023-12 以降)は、3年先がない
    assert df["nocut"].max() >= 10               # 20年分の履歴で、非減配10年以上を数えられる


def test_no_lookahead():
    """時点 t より後のデータを変えても、t の指標は変わらない(先読みしていない)。"""
    fr = frames(1)["1300"]
    t = pd.Timestamp("2018-06-30")
    a = pd.DataFrame(bt.stock_rows("x", fr, [t], with_score=True))
    fut = fr.copy()
    after = fut.index > t
    fut.loc[after, "Close"] *= 7
    fut.loc[after, "Dividends"] = 0.0
    b = pd.DataFrame(bt.stock_rows("x", fut, [t], with_score=True))
    cols = [c for c in a.columns if not c.startswith("fwd")]
    pd.testing.assert_frame_equal(a[cols], b[cols])
    assert a["fwd1"].iloc[0] != b["fwd1"].iloc[0]   # その後のリターンは、変わる


def test_cut_resets_nocut():
    fr = frames(2)
    cut, keep = fr["1301"], fr["1300"]   # 奇数の銘柄は、2012年と2020年に減配
    d = pd.Timestamp("2021-12-31")
    nc_cut = bt.stock_rows("c", cut, [d])[0]["nocut"]
    nc_keep = bt.stock_rows("k", keep, [d])[0]["nocut"]
    assert nc_cut < nc_keep


def test_report_runs_and_has_sections():
    panel = bt.build_panel(frames(40), bt.rebalance_dates("2005-01-01", END), with_score=True)
    md = bt.report(panel, {"stocks": 40})
    for h in ("# 高配当株の指標の検証", "生存者バイアス", "## 1. ルールごとの成績(その後1年", "## 1. ルールごとの成績(その後3年", "## 2. 指標ごとの比較", "## 3. 期間ごとの安定性"):
        assert h in md
    assert "優良の候補 + 買い時利回り" in md and "簡易スコア上位20%" in md


def test_report_without_score_still_works():
    panel = bt.build_panel(frames(40), bt.rebalance_dates("2005-01-01", END), with_score=False)
    md = bt.report(panel, {"stocks": 40})
    assert "## 2. 指標ごとの比較" in md and "簡易スコア上位20%" not in md


def test_ic_is_computed_with_enough_stocks(tmp_path):
    """1時点に30銘柄以上あるとき、順位相関(IC)が計算できる(scipy がなくても)。実データ(約3,000銘柄)と同じ経路。"""
    panel = bt.build_panel(frames(150, seed=3), bt.rebalance_dates("2005-01-01", END), with_score=False)
    u = bt.universe(panel)
    assert u.groupby("date").size().max() >= 30
    q = bt.quintiles(u, "yield", 1)
    assert q and not np.isnan(q["ic"]) and len(q["q"]) == 5
    md = bt.report(panel, {"stocks": 150})
    assert "nan" not in md.lower()


def test_report_from_saved_panel(tmp_path):
    """保存した panel.csv.gz から、レポートだけ作り直せる(取得し直さずに済む)。"""
    panel = bt.build_panel(frames(40), bt.rebalance_dates("2005-01-01", END), with_score=False)
    f = tmp_path / "panel.csv.gz"
    panel.to_csv(f, index=False)
    out = tmp_path / "out"
    bt.main(["--from-panel", str(f), "--out", str(out)])
    assert "## 1. ルールごとの成績" in (out / "backtest-report.md").read_text(encoding="utf-8")


def test_extra_sections_are_in_report():
    """追加検証(規模をそろえた比較・利回り×非減配・規模の階級別)が、レポートに出る。"""
    panel = bt.build_panel(frames(150, seed=5), bt.rebalance_dates("2005-01-01", END), with_score=True)
    md = bt.report(panel, {"stocks": 150})
    for h in ("# 追加検証", "## 4. 利回りの水準と非減配年数の組み合わせ(その後1年", "## 5. 利回り × 非減配年数(その後3年", "## 6. 規模の階級ごとの結果",
              "## 7. 指標ごとの比較(規模をそろえた版", "## 8. 期間ごとの安定性", "規模をそろえた差"):
        assert h in md, h
    assert "nan" not in md.lower()


def test_size_neutral_excess_averages_to_zero_in_each_tier():
    u = bt.universe(bt.build_panel(frames(150, seed=7), bt.rebalance_dates("2005-01-01", END), with_score=False))
    m = u.dropna(subset=["fwd1_exs"]).groupby(["date", "tier"], observed=True)["fwd1_exs"].mean()
    assert m.abs().max() < 1e-9   # 同じ時点・同じ規模の階級の平均との差なので、階級の中の平均は、0
