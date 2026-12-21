"""個別株(kind: stock)を、実際の Yahoo から取り、etf.build まで通るかを確認する(使い捨て)。"""
import json
import sys
import time
from datetime import date

from pipeline import config, etf

cfg = config.load_etfs()
stocks = [e for e in cfg["etfs"] if e.get("kind") == "stock"]
print("stocks", len(stocks))
ok, bad, t0 = [], [], time.time()
for e in stocks:
    try:
        raw = etf.fetch_retry(e["symbol"], e)
        out = etf.build(raw, date.today())
        m, c = out["metrics"], out["company"]
        ok.append(out)
        print(f'{e["symbol"]:5s} {out["sector"]!s:12s} 利回り {m["yield"]} 増配{m["increase_years"]} 非減配{m["nocut_years"]} 履歴{out["history_years"]}年 '
              f'PER {c["per"]} PBR {c["pbr"]} ROE {c["roe"]} 配当性向 {c["payout"]} 時価総額 {c["market_cap"]} 予想配当 {c["fwd_dps"]}')
    except Exception as ex:
        bad.append(e["symbol"])
        print("FAILED", e["symbol"], type(ex).__name__, str(ex)[:120])
print(f"ok {len(ok)} failed {bad} ({(time.time() - t0) / 60:.1f} min)")
none = {k: sum(1 for o in ok if o["company"][k] is None) for k in ("per", "pbr", "roe", "payout", "market_cap", "eps", "fwd_dps")}
print("company が None の数:", none, " sector None:", sum(1 for o in ok if not o["sector"]))
print("配当なし/少ない:", [o["symbol"] for o in ok if not o["metrics"]["yield"] or o["metrics"]["yield"] < 0.5])
