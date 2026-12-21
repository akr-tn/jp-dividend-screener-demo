"""東証(JPX)が毎月公表している「規模別・業種別 PER・PBR」(perpbrYYYYMM.xlsx)を取り、同業比の基準にする。

- 取得元: https://www.jpx.co.jp/markets/statistics-equities/misc/04.html (無料。登録不要)。最新の月のファイルを、ページのリンクから探す
- 中身: 市場(プライム・スタンダード・グロース)×33業種の、会社数・単純平均PER・単純平均PBR(ほかに加重平均もあるが、使わない)
  PERは、マイナス・1000倍以上の会社を除いた平均。表の値は、小数1桁
- 取れないとき(サイトの変更・停止など)は、前回保存したファイルを使う。それも無ければ None(同業比は、取得銘柄どうしの中央値にもどる)
"""
import io
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

import requests

PAGE = "https://www.jpx.co.jp/markets/statistics-equities/misc/04.html"
UA = {"User-Agent": "Mozilla/5.0 (dividend screener; personal study)"}
MARKETS = {"プライム市場": "プライム", "スタンダード市場": "スタンダード", "グロース市場": "グロース"}


def _num(v):
    """数値ならそのまま。「－」(該当なし・マイナス)・「＊」(1000倍以上)・空は、None"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None      # NaN を除く


def latest_url(html: str, base: str = PAGE) -> str | None:
    """ページの中の perpbrYYYYMM.xlsx のリンクのうち、いちばん新しい月のもの"""
    found = {m.group(2): m.group(1) for m in re.finditer(r'href="([^"]*perpbr(\d{6})\.xlsx)"', html)}
    return urljoin(base, found[max(found)]) if found else None


def parse(content: bytes) -> dict | None:
    """xlsx の先頭の表(連結・規模別・業種別)から、{"month": "2026/11", "rows": {市場: {業種: {"per","pbr","n"}}}} を作る。読めなければ None"""
    import pandas as pd
    df = pd.ExcelFile(io.BytesIO(content)).parse(0, header=None)
    head = next((i for i in range(min(len(df), 10)) if str(df.iloc[i, 0]).strip() == "年月"), None)
    if head is None:
        return None
    names = [str(v).replace("\n", "").replace(" ", "") for v in df.iloc[head]]

    def col(prefix: str):
        return next((j for j, n in enumerate(names) if n.startswith(prefix)), None)
    c_n, c_per, c_pbr = col("会社数"), col("単純＿PER"), col("単純＿PBR")
    if None in (c_n, c_per, c_pbr):
        return None
    rows: dict[str, dict[str, dict]] = {}
    month = None
    for i in range(head + 1, len(df)):
        market = MARKETS.get(str(df.iloc[i, 1]).strip())
        kind = str(df.iloc[i, 3]).replace("\u3000", " ").strip()
        if not market or not re.match(r"^\d+\s", kind):         # 「総合」「製造業」などの合計の行は、使わない
            continue
        sector = re.sub(r"^\d+\s+", "", kind)
        n = _num(df.iloc[i, c_n])
        rows.setdefault(market, {})[sector] = {"per": _num(df.iloc[i, c_per]), "pbr": _num(df.iloc[i, c_pbr]), "n": int(n) if n else 0}
        month = month or str(df.iloc[i, 0]).strip()
    return {"month": month, "rows": rows} if rows else None


def fetch(timeout: int = 40) -> dict | None:
    """東証から最新の月を取る。失敗したら None(理由を表示)"""
    try:
        page = requests.get(PAGE, headers=UA, timeout=timeout)
        page.raise_for_status()
        url = latest_url(page.text)
        if not url:
            print("JPX SECTOR: PER・PBRのファイルのリンクが見つかりません")
            return None
        res = requests.get(url, headers=UA, timeout=timeout)
        res.raise_for_status()
        data = parse(res.content)
        if not data:
            print(f"JPX SECTOR: 表の形が想定と違います ({url})")
        return data
    except Exception as e:       # ネットワーク・形式の変更など。同業比は、前回の値か、取得銘柄どうしの中央値で続ける
        print(f"JPX SECTOR: 取得に失敗しました ({type(e).__name__}: {e})")
        return None


def load(path: Path) -> dict | None:
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d.get("rows") else None
    except (OSError, ValueError):
        return None


def save(path: Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def get_baseline(path: Path, fetcher=None) -> dict | None:
    """最新を取って保存する。取れなければ、前回保存したものを使う(それも無ければ None)"""
    data = (fetcher or fetch)()      # 呼ぶ時点の fetch を使う(テストで差し替えられるように)
    if data:
        data["fetched_on"] = date.today().isoformat()
        save(path, data)
        print(f"JPX SECTOR: {data['month']} の業種別PER・PBRを取得 ({sum(len(v) for v in data['rows'].values())}行)")
        return data
    old = load(path)
    print("JPX SECTOR: " + (f"前回保存の {old['month']} を使います" if old else "基準なし(同業比は取得銘柄どうしの中央値)"))
    return old


def lookup(baseline: dict | None, market: str | None, sector: str | None) -> dict | None:
    """その市場・業種の行。会社数が少ない・無い行は、基準に使えないので、呼ぶ側で判断する"""
    if not baseline or not market or not sector:
        return None
    return (baseline.get("rows") or {}).get(market, {}).get(sector)
