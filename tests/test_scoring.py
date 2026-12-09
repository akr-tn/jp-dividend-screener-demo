from pipeline.scoring import buy_signal, label_for


def test_labels():
    assert label_for(70) == "買い時" and label_for(69) == "検討"
    assert label_for(50) == "検討" and label_for(49) == "様子見"


def test_max_score_is_100():
    m = {"yield_percentile": 90, "yield_avg5": 3.0, "per": 10, "pbr": 1.0,
         "ma200_dev": -8, "payout": 40, "nocut_years": 12}
    score, label, reasons = buy_signal(m)
    assert (score, label) == (100, "買い時") and len(reasons) == 6


def test_missing_metrics_are_excluded_not_penalised():
    score, _, reasons = buy_signal({"nocut_years": 10})  # 非減配ルールだけ
    assert score == 100 and len(reasons) == 1


def test_low_quality_is_wait():
    m = {"yield_percentile": 5, "yield_avg5": 3.0, "per": 40, "pbr": 4,
         "ma200_dev": 30, "payout": 120, "nocut_years": 0}
    assert buy_signal(m)[1] == "様子見"
