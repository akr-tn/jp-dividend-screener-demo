import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { defaultFilters, filterStocks, sortStocks } from "./stocks";

function stock(code: string, name: string, over: { yield?: number | null; nocut?: number; score?: number; label?: Stock["signal"]["label"] } = {}): Stock {
  return {
    code, name, sector: null, policy: "", updated: "2026-01-01",
    metrics: {
      price: 1000, yield: over.yield === undefined ? 3 : over.yield, ttm_dividend: 30, yield_avg5: 3,
      yield_percentile: 50, increase_years: 0, nocut_years: over.nocut ?? 0, ma200_dev: 0, dividend_cagr: null, annual_years: 8, earnings_stable: null, latest_loss: null,
      debt_to_equity: null, current_ratio: null, fcf: null, fcf_coverage: null, volatility: null, avg_turnover: null,
      per_vs_sector: null, pbr_vs_sector: null, per: null, pbr: null,
      roe: null, payout: null, eps: null, op_margin: null, revenue_growth: null, earnings_growth: null, market_cap: null,
    },
    signal: { score: over.score ?? 50, label: over.label ?? "検討", raw_score: over.score ?? 50, reasons: [], categories: [], warnings: [] },
    annual_dividends: [], yield_history: [], price_history: [], financials: [],
  };
}

const none = new Set<string>();
const A = stock("1111", "アルファ", { yield: 4, nocut: 10, score: 80, label: "買い時" });
const B = stock("2222", "ベータ", { yield: 2, nocut: 3, score: 40, label: "様子見" });
const C = stock("3333", "ガンマ", { yield: null, nocut: 0, score: 60 });

describe("filterStocks", () => {
  it("検索はコードと銘柄名に効く", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, query: "ベータ" }, none)).toEqual([B]);
    expect(filterStocks([A, B, C], { ...defaultFilters, query: "1111" }, none)).toEqual([A]);
  });
  it("最低利回り・最低非減配・買い時のみ", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, minYield: 3 }, none)).toEqual([A]);
    expect(filterStocks([A, B, C], { ...defaultFilters, minNocut: 5 }, none)).toEqual([A]);
    expect(filterStocks([A, B, C], { ...defaultFilters, onlyBuy: true }, none)).toEqual([A]);
  });
  it("お気に入りのみ", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, onlyFav: true }, new Set(["2222"]))).toEqual([B]);
  });
});

describe("sortStocks", () => {
  it("降順・昇順", () => {
    expect(sortStocks([B, A], "score", -1, none)).toEqual([A, B]);
    expect(sortStocks([A, B], "score", 1, none)).toEqual([B, A]);
  });
  it("値なしは並び順に関係なく末尾", () => {
    expect(sortStocks([C, A, B], "yield", -1, none).map((s) => s.code)).toEqual(["1111", "2222", "3333"]);
    expect(sortStocks([C, A, B], "yield", 1, none).map((s) => s.code)).toEqual(["2222", "1111", "3333"]);
  });
  it("元の配列は変更しない", () => {
    const src = [B, A];
    sortStocks(src, "score", -1, none);
    expect(src).toEqual([B, A]);
  });
});
