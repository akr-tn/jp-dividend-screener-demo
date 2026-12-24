"""パスと設定ファイルの読み込み(場所の定義はここだけ)。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "public" / "data" / "stocks.json"
TICKERS_PATH = ROOT / "tickers.json"
SCREENING_PATH = ROOT / "screening.json"
ETFS_PATH = ROOT / "etfs.json"                       # 米国ETFの一覧(コード・名前・グループ)
CHANGES_PATH = ROOT / "public" / "data" / "changes.json"
DISCLOSURE_PATH = ROOT / "public" / "data" / "disclosures.json"   # 配当の発表(適時開示)
BREAKDOWN_PATH = ROOT / "public" / "data" / "dividend_breakdown.json"   # 配当の内訳(普通配当と、特別配当・記念配当。pipeline/breakdown.py)
FORECAST_PATH = ROOT / "public" / "data" / "dividend_forecast.json"   # 会社予想の配当(決算短信のXBRLから。pipeline/forecast.py)
NOTIFY_STATE_PATH = ROOT / "data" / "notify_state.json"   # 通知の状態(確認済みの判定・送る前の通知)。公開サイトには出さない
LIVE_DIR = ROOT / "data" / "live"          # ライブ検証の毎日の記録(公開しない。3年分)
LIVE_CHECK_PATH = ROOT / "public" / "data" / "live_check.json"
ETF_DATA_PATH = ROOT / "public" / "data" / "etfs.json"
REITS_PATH = ROOT / "reits.json"                     # J-REITの設定(グループの説明・JPXの一覧に載らない銘柄)
REIT_DATA_PATH = ROOT / "public" / "data" / "reits.json"
REIT_RAW_PATH = ROOT / "cache" / "reit_raw.json.gz"   # J-REITの生データ(Actionsのキャッシュで引き継ぐ)
ETF_RAW_PATH = ROOT / "cache" / "etf_raw.json.gz"    # 米国ETFの生データ(株とは別に保存。Actionsのキャッシュで引き継ぐ)
JPX_SECTOR_PATH = ROOT / "data" / "jpx_sector.json"   # 東証の業種別PER・PBR(同業比の基準)。取れないときに前回の値を使うので、Gitに入れる(公開サイトには出さない)
RAW_PATH = ROOT / "cache" / "raw.json.gz"   # 取得した生データ(Gitには含めず、Actionsのキャッシュで引き継ぐ)


# 優良銘柄の基準。screening.json の quality(優良枠)と同じ値を、全銘柄に当てはめて「優良」の印にする
QUALITY_DEFAULTS = {"min_nocut_years": 10, "min_increase_years": 3,
                    "min_yield": 3.0,     # 利回りの下限(%)。10年の検証で、利回り3%未満の優良は、その後のリターンが弱かった
                    "max_payout": 50.0,   # 配当性向の上限(%)。高すぎると、増配の余力がない
                    "min_roe": 10.0,       # ROEの下限(%)。マイナス(赤字)も除く
                    "min_market_cap_oku": 1000.0,   # 時価総額の下限(億円)
                    "min_turnover_man": 10000.0}    # 1日の平均売買代金の下限(万円)=流動性
# 利回り・配当性向・ROE・時価総額・売買代金が取れない銘柄は、その条件では除かない


def quality_criteria(cfg: dict | None = None) -> dict:
    """優良銘柄の基準(非減配・連続増配の年数)。cfg は screening.json の quality 節。"""
    c = {**QUALITY_DEFAULTS, **{k: v for k, v in (cfg or {}).items() if k in QUALITY_DEFAULTS}}
    return {k: (int(v) if k.endswith("_years") else float(v)) for k, v in c.items()}


def load_tickers() -> list[dict]:
    return json.loads(TICKERS_PATH.read_text())


def load_screening() -> dict:
    return json.loads(SCREENING_PATH.read_text())


# 詳細の画面だけで使う、重い項目(全体の約75%)。一覧の stocks.json からは外し、銘柄ごとの public/data/stock/<コード>.json に出す。
# 詳細を開いたときだけ読むので、スマホの最初の読み込みが軽くなる(約19MB → 約4MB。圧縮後は約3.9MB → 約0.5MB)
DETAIL_FIELDS = ("annual_dividends", "dividend_check", "dividend_est", "yield_history", "price_history", "technical", "financials", "quarters",
                 "earnings", "business", "industry_en", "website", "employees", "extras", "trends", "more")


def detail_dir() -> Path:
    """詳細データの置き場。一覧(stocks.json)と同じ場所の stock/(テストで DATA_PATH を差し替えると、一緒に動く)"""
    return DATA_PATH.parent / "stock"


def split_detail(stock: dict) -> tuple[dict, dict]:
    """1銘柄を、一覧用と詳細用に分ける。詳細用 = DETAIL_FIELDS + 判定の根拠(signal.reasons)。元の辞書は変えない"""
    signal = stock.get("signal") or {}
    lite = {k: v for k, v in stock.items() if k not in DETAIL_FIELDS}
    lite["signal"] = {k: v for k, v in signal.items() if k != "reasons"}
    detail = {k: stock[k] for k in DETAIL_FIELDS if k in stock}
    cr = stock.get("cut_risk")
    if cr:       # 一覧には、低・中・高と点だけ。理由(文)は、詳細に出す
        lite["cut_risk"] = {"level": cr.get("level"), "pts": cr.get("pts"), "checks": cr.get("checks")}
        detail["cut_risk_factors"] = cr.get("factors") or []
    dq = stock.get("data_quality")
    if dq:       # 一覧には、良好・注意・不足と件数だけ。項目の文は、詳細に出す
        lite["data_quality"] = {"level": dq.get("level"), "warns": dq.get("warns"), "missing": dq.get("missing")}
        detail["data_quality_items"] = dq.get("items") or []
    detail["reasons"] = signal.get("reasons", [])
    return lite, detail


def now_jst() -> str:
    """いまの日本時間(分まで)。例: 2026-12-15T16:05+09:00。画面の「更新」の時刻に使う"""
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="minutes")


def test_view_path() -> Path:
    """「テスト」タブのデータ(pipeline/testview.py)。一覧と同じ場所に置く"""
    return DATA_PATH.parent / "test_view.json"


def write_dataset(stocks: list[dict], generated, sample: bool, failed: list[str], quality: dict | None = None,
                  mock: bool = False, generated_at: str | None = None, track_changes: bool = True) -> None:
    """track_changes: 前回の更新との違い(changes.json)を、記録するか。取得し直していない再ビルドでは、False(同じデータの比べ直しで、通知が増えないように)。
    quality: 優良銘柄の基準(画面の説明に使う)。mock: 更新ジョブの動作確認用に、合成データを出力したことを示す。
    generated_at: データを取得し終えた時刻(日本時間のISO形式)。分からない(古い保存の生データを使った)ときは None で、画面は日付だけを出す。
    一覧(stocks.json)と、銘柄ごとの詳細(stock/<コード>.json)に分けて出す。詳細は、毎回、置き直す(外れた銘柄のファイルは消す)。"""
    lite, details, boards = [], {}, {}
    for s in stocks:
        boards[s["code"]] = s.get("board")
        a, b = split_detail({k: v for k, v in s.items() if k != "board"})
        lite.append(a)
        details[s["code"]] = b
    out = {"generated": generated.isoformat(), "generated_at": generated_at, "sample": sample, "mock": mock, "failed": failed,
           "quality_criteria": quality_criteria(quality), "stocks": lite}
    # 前回の更新との違い(通知)。前の一覧を、置き直す前に読む
    from .changes import build_changes, read_json
    from . import notify
    state = notify.load(NOTIFY_STATE_PATH)
    transitions: list = []
    ch = build_changes(read_json(DATA_PATH), read_json(CHANGES_PATH), lite, generated_at, generated.isoformat(), sample or mock, state, transitions) if track_changes else None
    if ch is not None:
        notify.queue(state, transitions, ch["runs"][0]["events"], lite)
        notify.save(NOTIFY_STATE_PATH, state)
        CHANGES_PATH.write_text(json.dumps(ch, ensure_ascii=False, separators=(",", ":")))
    if track_changes and not (sample or mock):
        # ライブ検証: 取引日ごとに1回、全銘柄の判定・指標・チェックを記録し(3年分)、30日ごとのその後の値動きを、月別に集計する
        from . import livecheck
        today = generated.isoformat()
        livecheck.record_today(LIVE_DIR, lite, details, today)
        LIVE_CHECK_PATH.write_text(json.dumps(livecheck.evaluate(LIVE_DIR, today), ensure_ascii=False, separators=(",", ":")))
    d = detail_dir()
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.json"):
        old.unlink()
    for code, body in details.items():
        (d / f"{code}.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")))
    from . import board
    board.write(DATA_PATH.parent / "board", boards, [s["code"] for s in stocks])
    from . import testview
    testview.write(test_view_path(), lite, details, carry=not (sample or mock))
    DATA_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))   # 一覧は最後(詳細が揃ってから、新しい一覧を出す)


def load_etfs() -> dict:
    """etfs.json: {"groups": [{name, note}], "etfs": [{symbol, name, group}]}。"""
    return json.loads(ETFS_PATH.read_text())


def split_technical(items: list[dict], key: str, out_dir: Path) -> list[dict]:
    """ETF・J-REITのテクニカル(移動平均線・MACDの系列。1つで約5〜10KB)を、一覧(etfs.json・reits.json)から外し、
    銘柄ごとのファイル(out_dir/<コード>.json = {"base": ..., "jpy": ...})に出す。ETFのタブを開くたびに、全銘柄分(数百KB)を
    読まないため(詳細を開いたときだけ、その銘柄の分を読む)。置き直すたびに、古いファイル(外れた銘柄)は消す。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.json"):
        old.unlink()
    lite = []
    for e in items:
        base = e.get("technical")
        jpy = (e.get("jpy") or {}).get("technical")
        if base or jpy:
            (out_dir / f"{e[key]}.json").write_text(json.dumps({"base": base, "jpy": jpy}, ensure_ascii=False, separators=(",", ":")))
        e = {k: v for k, v in e.items() if k != "technical"}
        if e.get("jpy"):
            e["jpy"] = {k: v for k, v in e["jpy"].items() if k != "technical"}
        lite.append(e)
    return lite


def split_yield(items: list[dict], key: str, out_dir: Path) -> list[dict]:
    """利回りの推移(営業日ごと。10年で約2,500点 × ドル・円)を、一覧(etfs.json)から外し、銘柄ごとのファイル
    (out_dir/<コード>.json = {"d": 日付, "u": ドル建て, "dj": 円建ての日付(ドル建てと違うときだけ), "j": 円建て})に出す。
    ETFのタブを開くたびに、全銘柄分(数MB)を読まないため(詳細を開いたときだけ、その銘柄の分を読む)。
    日付は、ドル建てと円建てで同じなので、1つだけ持つ。置き直すたびに、古いファイル(外れた銘柄)は消す。
    平均・偏差値・目安(買い時)などの数字は、一覧(metrics・jpy)に、そのまま残る。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.json"):
        old.unlink()
    lite = []
    for e in items:
        base = e.get("yield_history") or []
        jpy = (e.get("jpy") or {}).get("yield_history") or []
        if base or jpy:
            body: dict = {"d": [d for d, _ in base], "u": [v for _, v in base]}
            if jpy:
                jd = [d for d, _ in jpy]
                if jd != body["d"]:
                    body["dj"] = jd
                body["j"] = [v for _, v in jpy]
            (out_dir / f"{e[key]}.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")))
        e = {k: v for k, v in e.items() if k != "yield_history"}
        if e.get("jpy"):
            e["jpy"] = {k: v for k, v in e["jpy"].items() if k != "yield_history"}
        lite.append(e)
    return lite


def write_etf_dataset(etfs: list[dict], generated, sample: bool, failed: list[str], groups: list[dict],
                      mock: bool = False, fx: dict | None = None, vix: dict | None = None) -> None:
    """米国ETFのデータを public/data/etfs.json に出力する。sample/mock の意味は write_dataset と同じ。"""
    out = {"generated": generated.isoformat(), "sample": sample, "mock": mock, "failed": failed,
           "fx": fx, "vix": vix, "groups": groups, "etfs": split_yield(split_technical(etfs, "symbol", ETF_DATA_PATH.parent / "etf-tech"), "symbol", ETF_DATA_PATH.parent / "etf-yield")}
    ETF_DATA_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


def load_reits() -> dict:
    """reits.json: {"groups": [{name, note}], "extras": [{symbol, name, group}]}。J-REITの銘柄そのものは、JPXの一覧から取る。"""
    return json.loads(REITS_PATH.read_text())


def write_reit_dataset(reits: list[dict], generated, sample: bool, failed: list[str], groups: list[dict], mock: bool = False) -> None:
    """J-REITのデータを public/data/reits.json に出力する。sample/mock の意味は write_dataset と同じ。"""
    out = {"generated": generated.isoformat(), "sample": sample, "mock": mock, "failed": failed, "groups": groups,
           "reits": split_technical(reits, "symbol", REIT_DATA_PATH.parent / "reit-tech")}
    REIT_DATA_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
