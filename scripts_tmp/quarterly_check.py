"""四半期の決算と52週高値・安値が、日本株で取れるかの確認(使い捨て)。"""
import json, statistics
import yfinance as yf

CODES = ["8058", "9433", "7203", "8593", "8306", "2914", "4502", "9432", "1925", "8001",
         "2768", "3003", "5019", "7011", "9983", "6501", "4063", "8316", "1414", "2503"]
ROWS = {
    "revenue": ("Total Revenue", "Operating Revenue"),
    "op_income": ("Operating Income",),
    "net_income": ("Net Income",),
    "eps": ("Diluted EPS", "Basic EPS"),
}


def pick(df, col, keys):
    for k in keys:
        if k in df.index and df.at[k, col] == df.at[k, col]:
            return float(df.at[k, col])
    return None


summary = []
for c in CODES:
    code = f"{c}.T"
    t = yf.Ticker(code)
    out = {"code": c}
    # --- 四半期の損益計算書 ---
    for name in ("quarterly_income_stmt", "quarterly_balance_sheet", "quarterly_cashflow"):
        try:
            df = getattr(t, name)
            out[name] = {"columns": [x.strftime("%Y-%m-%d") for x in df.columns], "rows": len(df.index)}
            if name == "quarterly_income_stmt":
                out["items"] = {k: [pick(df, col, v) for col in df.columns] for k, v in ROWS.items()}
        except Exception as e:
            out[name] = f"ERR {type(e).__name__}: {e}"
    # --- 52週の高値・安値 ---
    try:
        info = t.info or {}
        hist = t.history(period="1y", auto_adjust=False)
        out["w52"] = {
            "info_high": info.get("fiftyTwoWeekHigh"), "info_low": info.get("fiftyTwoWeekLow"),
            "calc_high": float(hist["High"].max()) if len(hist) else None,
            "calc_low": float(hist["Low"].min()) if len(hist) else None,
            "calc_close_high": float(hist["Close"].max()) if len(hist) else None,
            "calc_close_low": float(hist["Close"].min()) if len(hist) else None,
            "price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "info_change52": info.get("52WeekChange"), "beta": info.get("beta"),
            "days": len(hist),
        }
    except Exception as e:
        out["w52"] = f"ERR {type(e).__name__}: {e}"
    summary.append(out)
    print(json.dumps(out, ensure_ascii=False, default=str))

print("\n===== 集計 =====")
n = len(summary)
ok_q = [s for s in summary if isinstance(s.get("quarterly_income_stmt"), dict) and s["quarterly_income_stmt"]["columns"]]
print("四半期の損益が取れた銘柄", len(ok_q), "/", n)
print("四半期の期数(損益):", sorted(len(s["quarterly_income_stmt"]["columns"]) for s in ok_q))
for key in ("revenue", "op_income", "net_income", "eps"):
    have = [s for s in ok_q if sum(v is not None for v in s["items"][key]) >= 4]
    have5 = [s for s in ok_q if sum(v is not None for v in s["items"][key]) >= 5]
    print(f"{key}: 4期以上 {len(have)} / 5期以上(前年同期との比較が可能) {len(have5)} / {n}")
ok_b = [s for s in summary if isinstance(s.get("quarterly_balance_sheet"), dict) and s["quarterly_balance_sheet"]["columns"]]
ok_c = [s for s in summary if isinstance(s.get("quarterly_cashflow"), dict) and s["quarterly_cashflow"]["columns"]]
print("四半期の貸借対照表が取れた", len(ok_b), "/ キャッシュフローが取れた", len(ok_c))
w = [s["w52"] for s in summary if isinstance(s.get("w52"), dict)]
print("52週: info の高値・安値が取れた", sum(1 for x in w if x["info_high"] and x["info_low"]), "/", n)
print("52週: 日足から計算できた", sum(1 for x in w if x["calc_high"] and x["calc_low"]), "/", n)
diffs = [abs(x["info_high"] - x["calc_high"]) / x["calc_high"] * 100 for x in w if x["info_high"] and x["calc_high"]]
print("info の高値と、日足の高値の差(%) 中央値/最大:", round(statistics.median(diffs), 2) if diffs else None, round(max(diffs), 2) if diffs else None)
