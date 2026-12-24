"""一覧の「チャート」表示(日足・週足・月足の終値)。銘柄ごとの小さい系列を、足の種類ごとの1ファイル(public/data/board/{d,w,m}.json)に出す。

画面は、選んだ足のファイルと、前日比に使う日足だけを読む。判定・点数には使わない。
"""
import json
from datetime import date
from pathlib import Path

POINTS = {"d": 60, "w": 52, "m": 60}     # 日足=約3か月、週足=1年、月足=5年


def _num(v: float):
    return int(v) if float(v).is_integer() else v


def series(prices) -> dict:
    """日次の (日付, 終値) から、足ごとの {"f": 最初の点の日付, "v": [終値]}。週足・月足は、その週・月の最後の終値(最新の週・月は、いままで)"""
    if not prices:
        return {}
    keys = {"d": lambda d: d, "w": lambda d: date.fromisoformat(d).isocalendar()[:2], "m": lambda d: d[:7]}
    out = {}
    for unit, key in keys.items():
        last = {}
        for d, c in prices:
            last[key(d)] = (d, c)
        pts = list(last.values())[-POINTS[unit]:]
        out[unit] = {"f": pts[0][0], "v": [_num(c) for _, c in pts]}
    return out


def write(out_dir: Path, boards: dict, codes) -> None:
    """boards: {コード: series の結果}。今回の系列がない銘柄(取得に失敗して、前の値を残した銘柄など)は、前のファイルの値を残す。外れた銘柄は消す"""
    out_dir.mkdir(parents=True, exist_ok=True)
    for unit in POINTS:
        path = out_dir / f"{unit}.json"
        try:
            old = json.loads(path.read_text(encoding="utf-8"))["s"]
        except (OSError, ValueError, KeyError):
            old = {}
        s = {}
        for c in codes:
            v = (boards.get(c) or {}).get(unit) or old.get(c)
            if v:
                s[c] = v
        path.write_text(json.dumps({"s": s}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
