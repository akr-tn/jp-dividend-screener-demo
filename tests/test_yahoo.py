import pandas as pd

from pipeline import yahoo


def stmt(rows):
    cols = [pd.Timestamp("2025-03-31"), pd.Timestamp("2024-03-31")]
    return pd.DataFrame(rows, index=cols).T


def test_pick_takes_the_first_available_key_in_order():
    df = stmt([{"Operating Revenue": 100.0, "Total Revenue": 120.0}, {"Operating Revenue": 90.0, "Total Revenue": float("nan")}])
    keys = ("Total Revenue", "Operating Revenue")
    assert yahoo.pick(df, df.columns[0], keys) == 120.0          # 先頭の候補があれば、それを使う
    assert yahoo.pick(df, df.columns[1], keys) == 90.0           # 先頭が欠損なら、次の候補


def test_pick_finds_revenue_when_only_operating_revenue_exists():
    """日本株は、Total Revenue がなく Operating Revenue だけのことが多い(これまで、売上高が全銘柄で取れていなかった)"""
    df = stmt([{"Operating Revenue": 18915995000000.0}, {"Operating Revenue": 18617601000000.0}])
    assert yahoo.pick(df, df.columns[0], ("Total Revenue", "Operating Revenue")) == 18915995000000.0


def test_pick_returns_none_when_no_key_has_a_value():
    df = stmt([{"Net Income": 1.0}, {"Net Income": 2.0}])
    assert yahoo.pick(df, df.columns[0], ("Total Revenue", "Operating Revenue")) is None
