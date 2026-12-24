import json

from pipeline import board


def test_series_takes_the_last_close_of_each_week_and_month():
    prices = [("2026-11-30", 90.0), ("2026-12-01", 91.5), ("2026-12-04", 92.0), ("2026-12-07", 93.0)]
    s = board.series(prices)
    assert s["d"] == {"f": "2026-11-30", "v": [90, 91.5, 92, 93]}
    assert s["w"] == {"f": "2026-12-04", "v": [92, 93]}
    assert s["m"] == {"f": "2026-11-30", "v": [90, 93]}
    assert board.series([]) == {}


def test_write_keeps_previous_series_for_stocks_without_new_data(tmp_path):
    a = board.series([("2026-12-01", 10.0)])
    board.write(tmp_path, {"1111": a, "2222": a}, ["1111", "2222"])
    board.write(tmp_path, {"1111": None}, ["1111"])
    assert json.loads((tmp_path / "d.json").read_text())["s"] == {"1111": a["d"]}
