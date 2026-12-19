"""取得した生データ(Yahooの出力)の保存と読み込み。

更新ジョブは、全銘柄を取得して(全取得)、生データを保存する。毎日の定期実行は、保存済みの生データに、直近の株価・配当・
info だけを足す(差分の更新)。決算などは、決算発表のあとと、週1回の全取得のときだけ取り直す。コードや設定を直しただけの
`main` への反映では、保存済みの生データから計算し直すだけで公開できる(約3分)。計算前の生データを保存するので、
指標やスコアのロジックを直しても、取得し直さずに反映できる。
"""
import gzip
import json
from datetime import date, timedelta
from pathlib import Path

# yahoo.fetch() の出力(生データ)の形を変えたら上げる。古いキャッシュは使わず、全取得に戻る
RAW_VERSION = 4   # 2: キャッシュフローに、投資CF・財務CF・フリーCFを追加(推移のグラフ用) / 3: 貸借対照表に、有利子負債(debt)を追加(無借金の判定用) / 4: info の全項目(info)と、決算表の全行(statements)を追加(使っていない項目も、あとから分析できるように)
# これより古い生データは使わず、取得し直す(古い株価を新しいものとして出さないため)
MAX_AGE_DAYS = 7


def save(path: Path, records: list[dict], failed: list[str], fetched_on: date, full_on: date | None = None, fetched_at: str | None = None) -> bool:
    """records: [{"tk": 候補の情報(code, watch, reason, ...), "raw": yahoo.fetch の出力}]。失敗しても処理は止めない。
    fetched_on: 取得した日(差分の更新でも、その日になる)。full_on: 全銘柄を取り直した日(差分の更新では、変わらない。省略すると fetched_on)。
    fetched_at: 取得し終えた時刻(日本時間のISO形式。画面の「更新」に出す)。省略できる(古い保存には、ない)。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": RAW_VERSION, "fetched_on": fetched_on.isoformat(), "full_on": (full_on or fetched_on).isoformat(),
                   "fetched_at": fetched_at, "failed": failed, "records": records}
        with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        return True
    except Exception as e:  # キャッシュは補助。保存できなくても公開は続ける
        print(f"RAW CACHE SAVE FAILED: {e}")
        return False


def load(path: Path, today: date | None = None, max_age_days: int = MAX_AGE_DAYS) -> dict | None:
    """使える生データがあれば {"fetched_on": date, "full_on": date, "fetched_at": str | None, "records": [...], "failed": [...]}、なければ None。

    ファイルがない・壊れている・形式のバージョンが違う・古すぎる、のどれでも None(=全取得に戻る)。
    """
    if not path.exists():
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version") != RAW_VERSION:
            print(f"RAW CACHE IGNORED: version {data.get('version')} != {RAW_VERSION}")
            return None
        fetched_on = date.fromisoformat(data["fetched_on"])
        if (today or date.today()) - fetched_on > timedelta(days=max_age_days):
            print(f"RAW CACHE IGNORED: fetched on {fetched_on}, older than {max_age_days} days")
            return None
        full_on = date.fromisoformat(data["full_on"]) if data.get("full_on") else fetched_on   # 古い保存(full_on なし)は、取得した日に全部取ったもの
        return {"fetched_on": fetched_on, "full_on": full_on, "fetched_at": data.get("fetched_at"), "records": data["records"], "failed": list(data.get("failed", []))}
    except Exception as e:
        print(f"RAW CACHE IGNORED: unreadable ({e})")
        return None
