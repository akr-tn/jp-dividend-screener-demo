import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// Python(pipeline.etf)が出力する etfs.json と、src/types.ts の型(Etf)が食い違っていないかの契約テスト
const data = JSON.parse(readFileSync("public/data/etfs.json", "utf-8"));

/** 利回りの推移の点数。新しいデータは、銘柄ごとのファイル(etf-yield/<コード>.json。日付の列 d・ドル建て u・円建て j)。古いデータは、一覧の中。
 *  ファイルの中身は、列の長さがそろっているかも確かめる */
function yieldPoints(e: { symbol: string; yield_history?: unknown[] }): number {
  if (e.yield_history) return e.yield_history.length;
  const f = `public/data/etf-yield/${e.symbol}.json`;
  if (!existsSync(f)) return 0;
  const y = JSON.parse(readFileSync(f, "utf-8"));
  expect(y.u.length, `${e.symbol} の u と d の長さ`).toBe(y.d.length);
  if (y.j) expect(y.j.length, `${e.symbol} の j と日付の長さ`).toBe((y.dj ?? y.d).length);
  return y.d.length;
}

const METRIC_KEYS = [
  "price", "price_date", "ttm_dividend", "yield", "yield_yahoo", "yield_avg", "yield_years", "yield_dev",
  "buy_yield", "buy_price", "to_buy_pct", "div_cagr_3y", "div_cagr_5y", "div_chg_last", "increase_years", "nocut_years", "payments_12m",
  "ret_1y", "ret_3y", "ret_5y", "price_ret_1y", "volatility", "drawdown_3y", "max_drawdown_5y", "price_pos",
  "expense_ratio", "aum", "nav", "avg_turnover", "beta", "stock_pct", "turnover_ratio",
];

describe("public/data/etfs.json", () => {
  it("トップレベル", () => {
    expect(data).toMatchObject({ generated: expect.any(String), sample: expect.any(Boolean), mock: expect.any(Boolean), failed: expect.any(Array), groups: expect.any(Array), etfs: expect.any(Array) });
    expect(data.etfs.length).toBeGreaterThan(0);
    for (const g of data.groups) expect(g).toMatchObject({ name: expect.any(String), note: expect.any(String) });
  });
  it("全ETFが型どおりの形をしている", () => {
    const groups = new Set(data.groups.map((g: { name: string }) => g.name));
    const seen = new Set<string>();
    for (const e of data.etfs) {
      expect(e).toMatchObject({ symbol: expect.any(String), name: expect.any(String), group: expect.any(String), currency: expect.any(String), history_years: expect.any(Number) });
      for (const k of ["name_en", "category", "family", "inception", "description"]) expect(e, `${e.symbol}.${k}`).toHaveProperty(k);
      for (const k of METRIC_KEYS) expect(e.metrics, `${e.symbol}.metrics.${k}`).toHaveProperty(k);
      expect(groups.has(e.group), `${e.symbol} のグループ`).toBe(true);
      expect(seen.has(e.symbol), `${e.symbol} の重複`).toBe(false);
      seen.add(e.symbol);
      expect(e.metrics.price).toBeGreaterThan(0);
      if (e.group === "金(ゴールド)") expect(yieldPoints(e), `${e.symbol} は分配金なし`).toBe(0);   // 金は、分配金が出ないので、利回りの推移がない
      else expect(yieldPoints(e), `${e.symbol} の利回りの推移`).toBeGreaterThan(0);
      expect(e.price_history.length).toBeGreaterThan(0);
      for (const a of e.annual_dividends) expect(a).toMatchObject({ year: expect.any(Number), dividend: expect.any(Number) });
      for (const h of e.top_holdings) expect(h).toMatchObject({ symbol: expect.any(String), name: expect.any(String) });
      for (const s of e.sectors) expect(s).toMatchObject({ label: expect.any(String), pct: expect.any(Number) });
    }
  });
  it("円建て(fx と各ETFの jpy)は、そろっているか、どちらもないか", () => {
    expect(data).toHaveProperty("fx");
    if (data.fx === null) {
      for (const e of data.etfs) expect(e.jpy, `${e.symbol}.jpy`).toBeNull();
      return;
    }
    expect(data.fx).toMatchObject({ pair: "USDJPY", date: expect.any(String), rate: expect.any(Number) });
    expect(data.fx.rate).toBeGreaterThan(50);
    for (const e of data.etfs) {
      expect(e.jpy, `${e.symbol}.jpy`).not.toBeNull();
      expect(e.jpy.price_history.length, `${e.symbol} 円の株価推移`).toBe(e.price_history.length);
      expect(e.jpy.annual_dividends.map((a: { year: number }) => a.year)).toEqual(e.annual_dividends.map((a: { year: number }) => a.year));
      for (const k of ["ttm_dividend", "ret_1y", "ret_3y", "ret_5y"]) expect(e.jpy, `${e.symbol}.jpy.${k}`).toHaveProperty(k);
    }
  });
});
