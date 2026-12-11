import yfinance as yf
for code in ["8058.T", "9433.T", "7203.T", "8593.T", "8306.T", "2914.T"]:
    t = yf.Ticker(code)
    df = t.financials
    print("==", code, "columns", [c.strftime("%Y-%m-%d") for c in df.columns])
    for k in df.index:
        if any(s in k for s in ("Revenue", "Sales", "Income", "EPS", "Operating", "Profit")):
            print("  ", k, [None if v != v else float(v) for v in df.loc[k].tolist()][:3])
