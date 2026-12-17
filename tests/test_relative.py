from pipeline.relative import annotate, sector_medians


def stock(code, sector, per, pbr):
    return {"code": code, "sector": sector,
            "metrics": {"per": per, "pbr": pbr, "nocut_years": 10, "increase_years": 5},
            "signal": {}}


def test_sector_medians_need_enough_peers():
    stocks = [stock(str(i), "銀行", 8 + i, 0.5 + i / 10) for i in range(4)] + [stock("x", "小業種", 10, 1)]
    med = sector_medians(stocks)
    assert med["銀行"]["per"] == 9.5 and "per" not in med["小業種"]


def test_annotate_sets_ratio_and_rescores():
    stocks = [stock(str(i), "銀行", p, 1.0) for i, p in enumerate([8, 10, 12, 14])] + [stock("x", None, 10, 1)]
    annotate(stocks)
    cheap, dear = stocks[0]["metrics"], stocks[3]["metrics"]
    assert cheap["per_vs_sector"] < 1 < dear["per_vs_sector"]
    assert stocks[4]["metrics"]["per_vs_sector"] is None   # 業種不明は対象外
    assert "categories" in stocks[0]["signal"]             # signal が再計算されている
    assert any("同業中央値比" in r["text"] for r in stocks[0]["signal"]["reasons"])


def test_annotate_keeps_risk_warnings_in_the_rescored_signal():
    """build が指標に入れた risk_warnings(配当が続かなくなりそうな兆し)が、annotate の再計算で、消えない"""
    stocks = [stock("1", "食料品", 10.0, 1.0), stock("2", "食料品", 12.0, 1.1)]
    for s in stocks:
        s["metrics"]["risk_warnings"] = ["営業キャッシュフローが、2期連続で減っています"]
    annotate(stocks)
    assert all("営業キャッシュフローが、2期連続で減っています" in s["signal"]["warnings"] for s in stocks)
