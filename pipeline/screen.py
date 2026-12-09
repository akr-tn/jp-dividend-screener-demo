"""東証全銘柄から、利回り条件に合う候補を絞り込む(無料: JPX公開一覧 + yfinance一括取得)。"""
import io, re, time
from urllib.parse import urljoin
from datetime import date, timedelta

import pandas as pd
import requests
import yfinance as yf

from .classify import size_from_jpx
from .metrics import best_streaks

JPX_PAGE = "https://www.jpx.co.jp/markets/statistics-equities/misc/01.html"
JPX_URLS = [
    "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx",
    "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls",
]
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; jp-dividend-screener-demo)"}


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
    """[(code, 日本語名, 33業種, 規模)]。ETF・REIT等は除外し、指定市場の内国株のみ。

    規模は JPX の「規模区分」から(大型/中型/小型)。区分のない銘柄は None。
    """
    df = pd.read_excel(io.BytesIO(download_list()), dtype=str)
    seg = df["市場・商品区分"].fillna("")
    mask = seg.apply(lambda s: "内国株式" in s and any(m in s for m in markets))
    df = df[mask]
    sizes = df["規模区分"] if "規模区分" in df.columns else [None] * len(df)
    return [(str(c).strip(), n, s if isinstance(s, str) and s != "-" else None, size_from_jpx(z))
            for c, n, s, z in zip(df["コード"], df["銘柄名"], df["33業種区分"], sizes)]


def universe_meta(universe):
    """{code: {name, sector, size}}。ウォッチ銘柄の業種・規模を補うのに使う。"""
    return {c: {"name": n, "sector": s, "size": z} for c, n, s, z in universe}


def screen_stats(codes, batch=150, pause=3.0, today=None, period="11y"):
    """{code: {price, ttm, yield, increase_years, nocut_years}}。

    株価と配当履歴を一括取得し(150銘柄ずつ・数十リクエスト)、利回りと増配/非減配年数を概算する。
    連続増配・非減配年数を数えるため、直近11年分(確定した10年+当年)を取る。
    """
    today = today or date.today()
    out = {}
    for i in range(0, len(codes), batch):
        chunk = codes[i:i + batch]
        syms = [f"{c}.T" for c in chunk]
        try:
            df = yf.download(syms, period=period, actions=True, group_by="ticker",
                             auto_adjust=False, threads=True, progress=False)
        except Exception as e:
            print(f"  batch {i} failed: {e}")
            continue
        for c, sym in zip(chunk, syms):
            try:
                out[c] = stats_from_frame(df[sym], today)
            except Exception:
                pass
        print(f"  screened {min(i + batch, len(codes))}/{len(codes)}")
        time.sleep(pause)
    return {k: v for k, v in out.items() if v}


def stats_from_frame(d, today):
    """1銘柄分のDataFrame(Close, Dividends)から概算の指標を返す。配当なしなら None。"""
    close = d["Close"].dropna()
    if close.empty:
        return None
    price = float(close.iloc[-1])
    div = d["Dividends"].fillna(0)
    divs = [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in div[div > 0].items()]
    since = today - timedelta(days=365)
    ttm = sum(a for ds, a in divs if date.fromisoformat(ds) > since)
    if price <= 0 or ttm <= 0:
        return None
    inc, nocut = best_streaks(divs, today)   # 決算月は未取得なので、12通りで数えた最大(最終判定は、取得後に決算月で行う)
    out = {"price": price, "ttm": ttm, "yield": ttm / price * 100, "increase_years": inc, "nocut_years": nocut}
    # 直近60営業日の平均売買代金(円)。詳細取得(yahoo.fetch)と同じ定義。優良の基準(流動性)を、候補の段階で先に当てはめるのに使う
    if "Volume" in d.columns:
        recent = d[["Close", "Volume"]].dropna().tail(60)
        if len(recent):
            out["turnover"] = float((recent["Close"] * recent["Volume"]).mean())
    return out


def pick(stats, universe, cfg, watch_codes=()):
    """候補を選ぶ。合計 max_stocks 銘柄まで。ウォッチ銘柄は別枠(常に表示)なので、数に入れず、除く。

    1. 優良の候補を、先に選ぶ(cfg["quality"]。最大 quality.max_stocks)。
       利回りが低めでも、非減配(設定すれば連続増配も)の実績が長い銘柄。利回りだけで絞ると、安定した配当の優良銘柄が漏れるため。
       並びは、非減配の長い順→連続増配の長い順→利回りの高い順。
    2. 残りの枠を、利回りの高い順で埋める。利回りが min_yield〜max_yield で、min_nocut_years 年以上減配のない銘柄。
       (減配を繰り返す銘柄は、利回りが高く出るだけなので、上位を占めて、実績のある銘柄を押し出さないようにする)
    両方に当てはまる銘柄は、優良として扱い、重複しない。
    """
    meta = universe_meta(universe)
    lo, hi = cfg["min_yield"], cfg["max_yield"]
    total = cfg["max_stocks"]
    candidates = {c: st for c, st in stats.items() if c not in watch_codes and c in meta}
    chosen = []

    q = cfg.get("quality") or {}
    if q.get("enabled"):
        min_turnover = q.get("min_turnover_man", 0) * 1e4   # 流動性が足りない銘柄は、どのみち優良になれないので、枠を使わない
        pool = [c for c, st in candidates.items()
                if q["min_yield"] <= st["yield"] <= hi
                and st["nocut_years"] >= q["min_nocut_years"] and st["increase_years"] >= q.get("min_increase_years", 0)
                and (st.get("turnover") is None or st["turnover"] >= min_turnover)]
        pool.sort(key=lambda c: (-stats[c]["nocut_years"], -stats[c]["increase_years"], -stats[c]["yield"]))
        chosen += [(c, "優良") for c in pool[: min(q["max_stocks"], total)]]

    taken = {c for c, _ in chosen}
    min_nocut = cfg.get("min_nocut_years", 0)
    high = sorted((c for c, st in candidates.items()
                   if c not in taken and lo <= st["yield"] <= hi and st["nocut_years"] >= min_nocut),
                  key=lambda c: -stats[c]["yield"])
    chosen += [(c, "高利回り") for c in high[: max(total - len(chosen), 0)]]

    return [{"code": c, "name": meta[c]["name"], "sector": meta[c]["sector"], "size": meta[c]["size"], "reason": why}
            for c, why in chosen]
