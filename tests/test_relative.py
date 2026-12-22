from pipeline.relative import annotate, sector_medians, sector_stats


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


def test_sector_stats_carry_the_peer_counts_and_medians_stay_compatible():
    stocks = [stock(str(i), "銀行", 8 + i, 0.5 + i / 10) for i in range(4)] + [stock("x", "小業種", 10, 1)]
    st = sector_stats(stocks)
    assert st["銀行"]["per"] == 9.5 and st["銀行"]["per_n"] == 4 and st["銀行"]["pbr_n"] == 4 and abs(st["銀行"]["pbr"] - 0.65) < 1e-9
    assert st["小業種"] == {}
    assert set(sector_medians(stocks)["銀行"]) == {"per", "pbr"}          # 中央値だけ(銘柄数は、入れない)


def test_annotate_records_the_baseline_behind_the_ratio():
    stocks = [stock(str(i), "銀行", p, 1.0) for i, p in enumerate([8, 10, 12, 14])] + [stock("x", "小業種", 10, 1)]
    annotate(stocks)
    m = stocks[0]["metrics"]
    assert m["per_sector_base"] == 11.0 and m["per_sector_n"] == 4 and m["pbr_sector_base"] == 1.0
    assert m["per_sector_src"] == "同業" and m["sector_base_month"] is None     # 東証の基準が無いので、取得銘柄どうしの中央値
    assert m["per_vs_sector"] == round(8 / 11.0, 2)
    small = stocks[4]["metrics"]                              # 同業が少ない業種は、基準も出さない
    assert small["per_sector_base"] is None and small["per_sector_n"] is None and small["per_sector_src"] is None


JPX = {"month": "2026/11", "rows": {"プライム": {"銀行業": {"per": 15.4, "pbr": 0.9, "n": 69}, "空運業": {"per": 10.4, "pbr": 1.2, "n": 2},
                                                  "保険業": {"per": None, "pbr": 1.4, "n": 11}}}}


def jstock(code, sector, per, pbr, market="プライム"):
    return {**stock(code, sector, per, pbr), "market": market}


def test_annotate_prefers_the_jpx_industry_average():
    stocks = [jstock(str(i), "銀行業", p, 0.9) for i, p in enumerate([8, 10, 12, 14])]
    annotate(stocks, JPX)
    m = stocks[0]["metrics"]
    assert m["per_sector_base"] == 15.4 and m["per_sector_n"] == 69 and m["per_sector_src"] == "東証" and m["sector_base_month"] == "2026/11"
    assert m["per_vs_sector"] == round(8 / 15.4, 2) and m["pbr_vs_sector"] == 1.0
    assert any("業種平均比" in r["text"] for r in stocks[0]["signal"]["reasons"])


def test_annotate_falls_back_to_peers_when_the_jpx_row_is_unusable():
    air = [jstock(str(i), "空運業", 9 + i, 1.0) for i in range(4)]          # 東証の会社数が2社 → 基準にしない。同業は4銘柄あるので、中央値
    annotate(air, JPX)
    assert air[0]["metrics"]["per_sector_src"] == "同業" and air[0]["metrics"]["per_sector_base"] == 10.5
    other = [jstock("a", "銀行業", 10, 1.0, market="スタンダード"), jstock("b", None, 10, 1.0), {**jstock("c", "銀行業", 10, 1.0), "market": None}]
    annotate(other, JPX)                                                   # 市場が表に無い・業種不明・市場不明 → 基準なし(同業も足りない)
    assert all(s["metrics"]["per_vs_sector"] is None and s["metrics"]["sector_base_month"] is None for s in other)


def test_annotate_mixes_sources_per_metric_and_records_the_month_only_when_jpx_is_used():
    ins = [jstock(str(i), "保険業", 10 + i, 1.4 + i / 10) for i in range(4)]    # 東証のPERは無い(マイナス平均など)→ PERは同業の中央値、PBRは東証
    annotate(ins, JPX)
    m = ins[0]["metrics"]
    assert m["per_sector_src"] == "同業" and m["pbr_sector_src"] == "東証" and m["sector_base_month"] == "2026/11"


def test_annotate_keeps_the_high_cut_risk_gate_in_the_rescored_signal():
    """減配リスクが「高」の銘柄は、annotate の再計算でも、買い時にならない(素点は残る)。「低」の銘柄は、そのまま"""
    stocks = [stock("1", "食料品", 10.0, 1.0), stock("2", "食料品", 10.0, 1.0)]   # 同じ指標の2銘柄。違うのは、減配リスクだけ
    for s in stocks:
        s["metrics"].update({"yield": 4.0, "yield_percentile": 95, "yield_avg": 3.0, "yield_years": 10.0, "yield_pct_3y": 95, "yield_pct_5y": 95})
    stocks[0]["cut_risk"] = {"level": "高"}
    stocks[1]["cut_risk"] = {"level": "低"}
    annotate(stocks)
    assert stocks[0]["signal"]["cut_risk_gate"]["limited"] and stocks[0]["signal"]["label"] != "買い時"
    assert stocks[0]["signal"]["score"] == 69 and stocks[0]["signal"]["raw_score"] == stocks[1]["signal"]["raw_score"] > 69
    assert not stocks[1]["signal"]["cut_risk_gate"]["limited"]
