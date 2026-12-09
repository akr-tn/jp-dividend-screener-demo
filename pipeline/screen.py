"""東証全銘柄から、利回り条件に合う候補を絞り込む(無料: JPX公開一覧 + yfinance一括取得)。"""
import io, re, time
from urllib.parse import urljoin
from datetime import date, timedelta

import pandas as pd
import requests
import yfinance as yf

JPX_PAGE = "https://www.jpx.co.jp/markets/statistics-equities/misc/01.html"
JPX_URLS = [
    "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx",
    "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls",
]
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; kabu-dividend-demo)"}


def find_links(html, base=JPX_PAGE):
    """一覧ページのHTMLから data_j の Excel リンクを探す。"""
    return [urljoin(base, h) for h in re.findall(r'href="([^"]*data_j[^"]*\.xlsx?)"', html, flags=re.I)]


def download_list():
    """既知のURL -> ページ内リンクの順に試し、最初に取れたExcelのバイト列を返す。"""
    errors, tried = [], set()
    urls = list(JPX_URLS)
    for attempt in range(2):
        for u in urls:
            if u in tried:
                continue
            tried.add(u)
            try:
                r = requests.get(u, timeout=60, headers=HEADERS)
                r.raise_for_status()
                return r.content
            except Exception as e:
                errors.append(f"{u}: {e}")
        if attempt == 0:  # 既知URLが全滅したら、ページからリンクを探す
            try:
                r = requests.get(JPX_PAGE, timeout=60, headers=HEADERS)
                r.raise_for_status()
                urls = find_links(r.text)
            except Exception as e:
                errors.append(f"{JPX_PAGE}: {e}")
    raise RuntimeError("JPX list not found; " + " | ".join(errors))


def load_universe(markets):
    """[(code, 日本語名, 33業種)]。ETF・REIT等は除外し、指定市場の内国株のみ。"""
    df = pd.read_excel(io.BytesIO(download_list()), dtype=str)
    seg = df["市場・商品区分"].fillna("")
    mask = seg.apply(lambda s: "内国株式" in s and any(m in s for m in markets))
    df = df[mask]
    return [(str(c).strip(), n, s if isinstance(s, str) and s != "-" else None)
            for c, n, s in zip(df["コード"], df["銘柄名"], df["33業種区分"])]


def screen_yields(codes, batch=150, pause=3.0, today=None):
    """{code: (price, ttm_dividend, yield%)}。バッチ取得なので数十リクエストで済む。"""
    today = today or date.today()
    since = today - timedelta(days=365)
    out = {}
    for i in range(0, len(codes), batch):
        chunk = codes[i:i + batch]
        syms = [f"{c}.T" for c in chunk]
        try:
            df = yf.download(syms, period="14mo", actions=True, group_by="ticker",
                             auto_adjust=False, threads=True, progress=False)
        except Exception as e:
            print(f"  batch {i} failed: {e}")
            continue
        for c, s in zip(chunk, syms):
            try:
                out[c] = yield_from_frame(df[s], since)
            except Exception:
                pass
        print(f"  screened {min(i + batch, len(codes))}/{len(codes)}")
        time.sleep(pause)
    return {k: v for k, v in out.items() if v}


def yield_from_frame(d, since):
    """1銘柄分のDataFrame(Close, Dividends)から (price, ttm, yield%) を返す。"""
    close = d["Close"].dropna()
    if close.empty:
        return None
    price = float(close.iloc[-1])
    div = d["Dividends"].fillna(0)
    ttm = float(div[div.index.date > since].sum())
    if price <= 0 or ttm <= 0:
        return None
    return price, ttm, ttm / price * 100


def pick(yields, universe, cfg, watch_codes=()):
    """利回り範囲で絞り、利回り降順に上位max_stocks。ウォッチ銘柄は常に含める。"""
    meta = {c: (n, s) for c, n, s in universe}
    rows = [(c, y) for c, (_, _, y) in yields.items() if cfg["min_yield"] <= y <= cfg["max_yield"]]
    rows.sort(key=lambda r: -r[1])
    picked = [c for c, _ in rows[: cfg["max_stocks"]] if c not in watch_codes]
    return [{"code": c, "name": meta[c][0], "sector": meta[c][1]} for c in picked]
