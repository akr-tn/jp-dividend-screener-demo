"""東証全銘柄から、利回り条件に合う候補を絞り込む(無料: JPX公開一覧 + yfinance一括取得)。"""
import io, re, time, unicodedata
from urllib.parse import urljoin
from datetime import date, timedelta

import pandas as pd
import requests
import yfinance as yf

from .classify import size_from_jpx
from .dividends import fix_split_day
from .metrics import best_streaks, build
from .scoring import buy_signal

JPX_PAGE = "https://www.jpx.co.jp/markets/statistics-equities/misc/01.html"
JPX_URLS = [
    "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx",
    "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls",
]
SWEET_YIELD = (3.0, 5.0)   # 過去の検証(バックテスト)で、その後のリターンが良かった利回りの範囲(%)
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


REIT_SEGMENT = "REIT"   # JPXの「市場・商品区分」に、REIT・インフラファンド等の区分は「REIT・ベンチャーファンド・カントリーファンド・インフラファンド」と入っている


def load_reit_universe():
    """JPXの一覧から、J-REIT(REIT・インフラファンド)の [(コード, 銘柄名)]。銘柄名は、全角を半角にそろえる。"""
    df = pd.read_excel(io.BytesIO(download_list()), dtype=str)
    seg = df["市場・商品区分"].fillna("")
    df = df[seg.apply(lambda x: REIT_SEGMENT in x)]
    return [(str(c).strip(), unicodedata.normalize("NFKC", str(n)).strip()) for c, n in zip(df["コード"], df["銘柄名"])]


MARKETS = ("プライム", "スタンダード", "グロース")


def market_of(segment):
    """JPXの「市場・商品区分」(「プライム(内国株式)」など)から、市場。内国株式以外(ETF・REIT・外国株など)や、不明は None。"""
    s = str(segment or "")
    if "内国株式" not in s:
        return None
    return next((m for m in MARKETS if m in s), None)


def load_markets():
    """{コード: 市場}。JPXの一覧の、内国株式すべて(利回りで絞る前の、全銘柄。ウォッチ銘柄にも市場を付けるため)。"""
    df = pd.read_excel(io.BytesIO(download_list()), dtype=str)
    seg = df["市場・商品区分"].fillna("")
    return {str(c).strip(): m for c, s in zip(df["コード"], seg) if (m := market_of(s))}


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
    if "Stock Splits" in d.columns:   # 株式分割と同じ日の配当は、Yahooが分割後の額に直さないことがある。候補の段階でも、詳細取得(yahoo.fetch)と同じく直す
        sp = d["Stock Splits"].fillna(0)
        divs, _ = fix_split_day(divs, [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in sp[sp > 0].items()])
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


def proxy_score(close, divs, d, today, inc, nocut):
    """簡易の買い時スコア(0〜100)。一括取得のデータ(株価・配当・売買代金)だけで計算できる範囲で、本来のルールをそのまま使う。

    使えるのは、割安度の一部(利回りの過去比・株価位置)、配当の安定性の一部(非減配・連続増配)、成長性の一部(配当の伸び)、
    タイミング(200日線・RSI・52週レンジ)、株価の安定性・流動性で、満点の約4割。取れない指標は、満点から外して、割合で出す。
    PER・PBR・財務・キャッシュ・収益性は、1銘柄ずつの詳細取得が必要なので、含まれない(取得後の本来のスコアとは、ずれる)。
    非減配・連続増配は、決算月が不明なので、12通りで数えた最大(最終判定は、取得後に決算月で行う)。取れなければ None。
    """
    try:
        prices = [(ts.strftime("%Y-%m-%d"), float(v)) for ts, v in close.items()]
        recent = d[["Close", "Volume"]].dropna().tail(60) if "Volume" in d.columns else None
        turnover = float((recent["Close"] * recent["Volume"]).mean()) if recent is not None and len(recent) else None
        raw = {"code": "", "name": "", "prices": prices, "dividends": divs, "avg_turnover": turnover,
               "fundamentals": {}, "financials": [], "balance": []}
        m = build(raw, today)["metrics"]
        return buy_signal({**m, "increase_years": inc, "nocut_years": nocut})["raw_score"]
    except Exception:
        return None


def pick(stats, universe, cfg, watch_codes=()):
    """候補を選ぶ。合計 max_stocks 銘柄まで。ウォッチ銘柄は別枠(常に表示)なので、数に入れず、除く。

    対象にする銘柄(次のどちらか):
    - 高利回り: 利回りが min_yield〜max_yield で、min_nocut_years 年以上減配のない銘柄(利回りだけが高い、不安定な銘柄を避ける)
    - 優良の候補(cfg["quality"]): 非減配(設定すれば連続増配も)の実績が長く、利回りが quality.min_yield 以上の銘柄
      (上限は quality.max_yield。null なら、なし。株価の急落で利回りが跳ね上がった優良株も、候補に残すため)
    条件を満たす銘柄が max_stocks を超えるときだけ、並べて絞る。順番は、優良の候補 → 利回りが3〜5%の銘柄(過去の検証で、その後が良かった水準)
    → 残り(利回りの低い順。高利回りほど、減配の罠が増えるため)。簡易の買い時スコアは、検証で、その後のリターンと逆の関係だったため、使わない。
    """
    meta = universe_meta(universe)
    lo, hi = cfg["min_yield"], cfg["max_yield"]
    q = cfg.get("quality") or {}
    # 優良の候補の、利回りの上限。長く配当を守ってきた銘柄が、ショック(株価の急落)で、利回りが跳ね上がっても、外さない。
    # 書かない: 高利回りと同じ上限(max_yield)。null: 上限なし。数: その値(%)
    qhi = q["max_yield"] if "max_yield" in q else hi
    qhi = float("inf") if qhi is None else qhi
    total = cfg["max_stocks"]
    cand = {c: st for c, st in stats.items() if c not in watch_codes and c in meta}

    quality = set()
    if q.get("enabled"):
        min_turnover = q.get("min_turnover_man", 0) * 1e4   # 流動性が足りない銘柄は、どのみち優良になれないので、枠を使わない
        quality = {c for c, st in cand.items()
                   if q["min_yield"] <= st["yield"] <= qhi
                   and st["nocut_years"] >= q["min_nocut_years"] and st["increase_years"] >= q.get("min_increase_years", 0)
                   and (st.get("turnover") is None or st["turnover"] >= min_turnover)}
    min_nocut = cfg.get("min_nocut_years", 0)
    high = {c for c, st in cand.items() if lo <= st["yield"] <= hi and st["nocut_years"] >= min_nocut}

    def key(c):   # 優良の候補 → 利回り3〜5% → 残り(利回りの低い順)。同じなら、非減配の長い順
        y = cand[c]["yield"]
        return (c not in quality, not (SWEET_YIELD[0] <= y < SWEET_YIELD[1]), y, -cand[c]["nocut_years"], c)

    pool = sorted(quality | high, key=key)
    print(f"pool: {len(pool)} stocks meet the conditions (優良の候補 {len(quality)} / 高利回り {len(high)}, 重なりを除く); taking the top {min(total, len(pool))}")   # 上限(max_stocks)で外れる銘柄が、いくつあるかを、ログで見られるように
    chosen = pool[:total]
    return [{"code": c, "name": meta[c]["name"], "sector": meta[c]["sector"], "size": meta[c]["size"],
             "reason": "優良" if c in quality else "高利回り"} for c in chosen]
