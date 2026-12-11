import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// Python(pipeline)が出力する stocks.json と、src/types.ts の型が食い違っていないかの契約テスト
const data = JSON.parse(readFileSync("public/data/stocks.json", "utf-8"));

const METRIC_KEYS = [
  "price", "price_date", "yield", "ttm_dividend", "yield_avg", "yield_years", "yield_percentile", "increase_years", "nocut_years",
  "ma200_dev", "per", "pbr", "roe", "payout", "eps", "op_margin", "revenue_growth", "earnings_growth", "market_cap",
  "dividend_cagr", "annual_years", "fy_month", "earnings_stable", "latest_loss",
  "debt_to_equity", "current_ratio", "fcf", "fcf_coverage", "volatility", "avg_turnover", "per_vs_sector", "pbr_vs_sector",
  "buy_yield", "buy_price", "to_buy_pct",
  "yield_dev", "yield_pct_3y", "yield_pct_5y", "per_vs_self", "per_median", "per_hist_n", "pbr_vs_self", "pbr_median", "pbr_hist_n",
  "price_pos", "drawdown_3y", "rsi14",
];

describe("public/data/stocks.json", () => {
  it("トップレベル", () => {
    expect(data).toMatchObject({ generated: expect.any(String), sample: expect.any(Boolean), stocks: expect.any(Array) });
    expect(data).toHaveProperty("mock");
    expect(data.quality_criteria).toMatchObject({ min_nocut_years: expect.any(Number), min_increase_years: expect.any(Number), min_yield: expect.any(Number), max_payout: expect.any(Number), min_roe: expect.any(Number), min_market_cap_oku: expect.any(Number), min_turnover_man: expect.any(Number) });
    expect(data.stocks.length).toBeGreaterThan(0);
  });
  it("全銘柄が型どおりの形をしている", () => {
    for (const s of data.stocks) {
      expect(s).toMatchObject({ code: expect.any(String), name: expect.any(String), policy: expect.any(String) });
      for (const k of ["sector", "size", "size_basis", "style", "quality"]) expect(s, `${s.code}.${k}`).toHaveProperty(k);
      for (const k of METRIC_KEYS) expect(s.metrics, `${s.code}.metrics.${k}`).toHaveProperty(k);
      expect(["買い時", "検討", "様子見", "見送り"]).toContain(s.signal.label);
      expect(Array.isArray(s.signal.reasons)).toBe(true);
      expect(Array.isArray(s.signal.warnings)).toBe(true);
      expect(s.signal.gate).toMatchObject({ passed: expect.any(Boolean), favorable: expect.any(Array), available: expect.any(Array), need: expect.any(Number) });
      if (!s.signal.gate.passed) expect(s.signal.label).not.toBe("買い時");   // 割安の根拠が足りなければ買い時にならない
      // 安定性・成長性が下限に届かなければ、買い時にならない(割安度だけで決まらない)
      if (s.signal.balance_gate && !s.signal.balance_gate.passed) expect(s.signal.label).not.toBe("買い時");
      if (s.signal.groups) {   // 古いデータ(次の更新まで)には、ない
        expect(s.signal.groups.map((g: { key: string }) => g.key)).toEqual(["value", "stability", "growth"]);
        for (const g of s.signal.groups as { score: number | null }[]) expect(g.score === null || (g.score >= 0 && g.score <= 100)).toBe(true);
      }
      expect(s.signal.categories.length).toBeGreaterThan(0);
      expect(s.signal.score).toBeLessThanOrEqual(s.signal.raw_score);
      for (const key of ["annual_dividends", "yield_history", "price_history", "financials"]) {
        expect(Array.isArray(s[key]), `${s.code}.${key}`).toBe(true);
      }
    }
  });
});
