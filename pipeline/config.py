"""パスと設定ファイルの読み込み(場所の定義はここだけ)。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "public" / "data" / "stocks.json"
TICKERS_PATH = ROOT / "tickers.json"
SCREENING_PATH = ROOT / "screening.json"


def load_tickers() -> list[dict]:
    return json.loads(TICKERS_PATH.read_text())


def load_screening() -> dict:
    return json.loads(SCREENING_PATH.read_text())


def write_dataset(stocks: list[dict], generated, sample: bool, failed: list[str]) -> None:
    out = {"generated": generated.isoformat(), "sample": sample, "failed": failed, "stocks": stocks}
    DATA_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
