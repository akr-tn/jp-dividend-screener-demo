"""J-REITの決算データ(貸借対照表・損益・キャッシュフロー)が、Yahooから取れるかを調べる(使い捨て)。
取れるなら、有利子負債の割合(LTVに近いもの)、自己資本比率、FFOの近似(純利益+減価償却費)に対する分配金の割合などを、Jリートのタブに足せる。"""
import json
import time

import yfinance as yf

INFO_KEYS = ["totalDebt", "totalCash", "bookValue", "priceToBook", "trailingPE", "payoutRatio", "dividendRate", "dividendYield",
             "trailingAnnualDividendRate", "operatingCashflow", "freeCashflow", "totalRevenue", "netIncomeToCommon", "ebitda",
             "returnOnEquity", "returnOnAssets", "debtToEquity", "marketCap", "sharesOutstanding", "enterpriseValue", "totalAssets"]
BS = ["Total Assets", "Total Debt", "Net Debt", "Stockholders Equity", "Total Equity Gross Minority Interest", "Cash And Cash Equivalents",
      "Net PPE", "Investment Properties", "Long Term Debt", "Current Debt", "Total Liabilities Net Minority Interest", "Share Issued", "Ordinary Shares Number"]
IS = ["Total Revenue", "Operating Revenue", "Operating Income", "Net Income", "Net Income Common Stockholders", "EBITDA", "Reconciled Depreciation", "Normalized EBITDA"]
CF = ["Operating Cash Flow", "Free Cash Flow", "Depreciation And Amortization", "Depreciation Amortization Depletion", "Cash Dividends Paid",
      "Common Stock Dividend Paid", "Issuance Of Capital Stock", "Common Stock Issuance", "Repayment Of Debt", "Issuance Of Debt", "Capital Expenditure"]


def pick(df, names):
    out = {}
    if df is None or getattr(df, "empty", True):
        return out
    for n in names:
        if n in df.index:
            row = df.loc[n]
            out[n] = [(str(c)[:10], None if v != v else float(v)) for c, v in row.items()]
    return out


def main():
    d = json.load(open("public/data/reits.json"))
    seen, codes = {}, []
    for r in d["reits"]:
        g = r.get("group")
        if r.get("category") == "etf" or str(r["symbol"]) in ("1343", "1488", "2556"):
            continue
        if seen.get(g, 0) < 2:
            seen[g] = seen.get(g, 0) + 1
            codes.append((r["symbol"], r["name"], g))
    print("== 対象", len(codes), [c[0] for c in codes])
    have = {"info": {}, "bs": {}, "is": {}, "cf": {}}
    first = True
    for code, name, g in codes:
        print(f"\n== {code} {name} ({g})")
        t = yf.Ticker(f"{code}.T")
        try:
            info = t.info or {}
        except Exception as e:
            info = {}
            print("  info失敗", repr(e)[:100])
        vals = {k: info.get(k) for k in INFO_KEYS}
        print("  info:", {k: v for k, v in vals.items() if v is not None})
        for k, v in vals.items():
            have["info"].setdefault(k, 0)
            have["info"][k] += v is not None
        for label, getter, names in (("bs", lambda: t.balance_sheet, BS), ("is", lambda: t.financials, IS), ("cf", lambda: t.cashflow, CF)):
            try:
                df = getter()
            except Exception as e:
                print(f"  {label}失敗", repr(e)[:100]); continue
            if first and df is not None and not df.empty:
                print(f"  [{label}の全項目]", list(df.index))
            got = pick(df, names)
            print(f"  {label}: 期の数={0 if df is None else df.shape[1]}", {k: v[:2] for k, v in got.items()})
            for n in names:
                have[label].setdefault(n, 0)
                have[label][n] += n in got and got[n][0][1] is not None
        first = False
        # 派生
        try:
            bs, inc, cf = t.balance_sheet, t.financials, t.cashflow
            ta, td, eq = (bs.loc[n].iloc[0] if n in bs.index else None for n in ("Total Assets", "Total Debt", "Stockholders Equity"))
            ni = inc.loc["Net Income"].iloc[0] if "Net Income" in inc.index else None
            da = next((cf.loc[n].iloc[0] for n in ("Depreciation And Amortization", "Depreciation Amortization Depletion") if n in cf.index), None)
            dv = next((cf.loc[n].iloc[0] for n in ("Cash Dividends Paid", "Common Stock Dividend Paid") if n in cf.index), None)
            ocf = cf.loc["Operating Cash Flow"].iloc[0] if "Operating Cash Flow" in cf.index else None
            f = lambda x: None if x is None or x != x else x
            ta, td, eq, ni, da, dv, ocf = map(f, (ta, td, eq, ni, da, dv, ocf))
            print("  派生: 有利子負債/総資産=", td and ta and round(td / ta * 100, 1), "% / 自己資本比率=", eq and ta and round(eq / ta * 100, 1),
                  "% / FFO近似=", ni is not None and da is not None and round(ni + da), "/ 分配金支払=", dv, "/ 営業CF=", ocf,
                  "/ 分配金÷FFO=", (ni is not None and da is not None and dv) and round(abs(dv) / (ni + da) * 100, 1), "%")
        except Exception as e:
            print("  派生失敗", repr(e)[:100])
        time.sleep(1.2)
    print("\n== 取れた数(対象", len(codes), "銘柄中)")
    for k, v in have.items():
        print(" ", k, {n: c for n, c in v.items() if c})
        print("   (ゼロ)", [n for n, c in v.items() if not c])


main()
