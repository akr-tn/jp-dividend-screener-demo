"""使い捨て: 米国ETFで、yfinanceから何が取れるかを調べる(結果は標準出力だけ)。"""
import sys, traceback
import yfinance as yf

TICKERS = ["VYM", "HDV", "SPYD", "SCHD", "VIG"]
INFO_KEYS = ["quoteType", "longName", "currency", "category", "fundFamily", "legalType", "totalAssets", "navPrice",
             "regularMarketPrice", "previousClose", "dividendYield", "dividendRate", "trailingAnnualDividendRate",
             "trailingAnnualDividendYield", "yield", "netExpenseRatio", "annualReportExpenseRatio", "ytdReturn",
             "threeYearAverageReturn", "fiveYearAverageReturn", "trailingPE", "priceToBook", "beta3Year", "fundInceptionDate",
             "exDividendDate", "lastDividendValue", "52WeekChange", "averageVolume"]

def p(*a): print(*a, flush=True)

for sym in TICKERS:
    p("=" * 70); p(sym)
    t = yf.Ticker(sym)
    try:
        info = t.info
        p("info 全項目数:", len(info))
        for k in INFO_KEYS:
            p(f"  {k}: {info.get(k, '(なし)')!r}")
    except Exception as e:
        p("info 失敗:", repr(e)[:200])
    try:
        h = t.history(period="max", auto_adjust=False)
        p("株価履歴:", len(h), "日 /", h.index[0].date() if len(h) else None, "〜", h.index[-1].date() if len(h) else None,
          "/ 列", list(h.columns))
    except Exception as e:
        p("history 失敗:", repr(e)[:200])
    try:
        d = t.dividends
        p("分配金:", len(d), "回 /", d.index[0].date() if len(d) else None, "〜", d.index[-1].date() if len(d) else None)
        if len(d):
            y = d.groupby(d.index.year).sum()
            p("  年間の分配額(直近8年):", {int(k): round(float(v), 3) for k, v in y.tail(8).items()})
            p("  直近4回:", [(str(i.date()), round(float(v), 4)) for i, v in d.tail(4).items()])
    except Exception as e:
        p("dividends 失敗:", repr(e)[:200])
    try:
        fd = t.funds_data
        for name in ["description", "fund_overview", "fund_operations", "asset_classes", "top_holdings", "equity_holdings", "sector_weightings"]:
            try:
                v = getattr(fd, name)
                if hasattr(v, "shape"): p(f"  funds_data.{name}: 表 {v.shape}\n{v.head(6).to_string()[:600]}")
                else: p(f"  funds_data.{name}: {str(v)[:300]}")
            except Exception as e:
                p(f"  funds_data.{name} 失敗:", repr(e)[:150])
    except Exception as e:
        p("funds_data 失敗:", repr(e)[:200])
    for name in ["financials", "balance_sheet", "cashflow"]:
        try:
            v = getattr(t, name)
            p(f"  {name}:", "空" if v is None or v.empty else f"{v.shape}")
        except Exception as e:
            p(f"  {name} 失敗:", repr(e)[:120])
sys.exit(0)
