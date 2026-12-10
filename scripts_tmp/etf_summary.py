import json
d = json.load(open("public/data/etfs.json"))
print("sample", d["sample"], "mock", d["mock"], "取得できた", len(d["etfs"]), "失敗", d["failed"])
f = lambda v, n=2: "-" if v is None else f"{v:.{n}f}"
print(f'{"sym":5} {"yield":>6} {"avg":>5} {"buy":>5} {"dev":>5} {"exp":>5} {"cagr5":>6} {"cagr3":>6} {"inc":>3} {"nocut":>5} {"pay":>3} {"r1":>6} {"r3":>6} {"r5":>6} {"aum(億$)":>9} {"hist":>5} {"top":>3} {"sec":>3}')
for e in d["etfs"]:
    m = e["metrics"]
    print(f'{e["symbol"]:5} {f(m["yield"]):>6} {f(m["yield_avg"]):>5} {f(m["buy_yield"]):>5} {f(m["yield_dev"],0):>5} {f(m["expense_ratio"]):>5} {f(m["div_cagr_5y"],1):>6} {f(m["div_cagr_3y"],1):>6} '
          f'{m["increase_years"]:>3} {m["nocut_years"]:>5} {m["payments_12m"]:>3} {f(m["ret_1y"],1):>6} {f(m["ret_3y"],1):>6} {f(m["ret_5y"],1):>6} {f((m["aum"] or 0)/1e8,0):>9} {e["history_years"]:>5} {len(e["top_holdings"]):>3} {len(e["sectors"]):>3}')

print("fx", d.get("fx"))
for e in d["etfs"]:
    j = e.get("jpy")
    if e["symbol"] in ("VYM", "SCHD", "PFFD", "AGG", "EDV", "QQQ"):
        m = e["metrics"]
        print(e["symbol"], "USD ret1/3/5", m["ret_1y"], m["ret_3y"], m["ret_5y"], "| JPY ret1/3/5", None if not j else (j["ret_1y"], j["ret_3y"], j["ret_5y"]),
              "| ttm$", m["ttm_dividend"], "ttm¥", None if not j else j["ttm_dividend"], "| price", m["price"], "yen pts", None if not j else len(j["price_history"]))
