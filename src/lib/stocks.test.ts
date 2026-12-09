import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { defaultDir, defaultFilters, filterStocks, inBuyZone, isStalePrice, latestPriceDate, sortStocks } from "./stocks";

function stock(code: string, name: string, over: { yield?: number | null; nocut?: number; score?: number; label?: Stock["signal"]["label"] } = {}): Stock {
  return {
    code, name, sector: null, policy: "", updated: "2026-01-01",
    metrics: {
      price: 1000, price_date: "2026-12-08", yield: over.yield === undefined ? 3 : over.yield, ttm_dividend: 30, yield_avg: 3, yield_years: 10,
      yield_percentile: 50, increase_years: 0, nocut_years: over.nocut ?? 0, ma200_dev: 0, dividend_cagr: null, annual_years: 8, earnings_stable: null, latest_loss: null,
      debt_to_equity: null, current_ratio: null, fcf: null, fcf_coverage: null, volatility: null, avg_turnover: null,
      per_vs_sector: null, pbr_vs_sector: null, buy_yield: null, buy_price: null, to_buy_pct: null, per: null, pbr: null,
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

describe("買い時ライン", () => {
  const withBuy = (code: string, to: number | null): Stock => {
    const s = stock(code, code);
    s.metrics.to_buy_pct = to;
    return s;
  };
  it("to_buy_pct が0以下、または既に達成していれば買い時圏", () => {
    expect(inBuyZone(withBuy("a", -3))).toBe(true);
    expect(inBuyZone(withBuy("b", 0))).toBe(true);
    expect(inBuyZone(withBuy("c", 5.2))).toBe(false);
    expect(inBuyZone(withBuy("d", null))).toBe(false);   // ライン未算出は買い時圏にしない
  });
  it("「買い時まで」は小さい順(近い順)が初期の並び", () => {
    expect(defaultDir("toBuy")).toBe(1);
    const rows = sortStocks([withBuy("far", 12), withBuy("zone", -4), withBuy("none", null), withBuy("near", 3)], "toBuy", 1, none);
    expect(rows.map((s) => s.code)).toEqual(["zone", "near", "far", "none"]);
  });
});

describe("株価の時点", () => {
  const at = (code: string, d: string | null): Stock => {
    const s = stock(code, code);
    s.metrics.price_date = d;
    return s;
  };
  it("最も新しい日付を返す(日付なしは無視)", () => {
    expect(latestPriceDate([at("a", "2026-12-05"), at("b", "2026-12-08"), at("c", null)])).toBe("2026-12-08");
    expect(latestPriceDate([at("a", null)])).toBeNull();
    expect(latestPriceDate([])).toBeNull();
  });
  it("最新より古い株価は注意表示の対象", () => {
    expect(isStalePrice(at("a", "2026-12-05"), "2026-12-08")).toBe(true);
    expect(isStalePrice(at("b", "2026-12-08"), "2026-12-08")).toBe(false);
    expect(isStalePrice(at("c", null), "2026-12-08")).toBe(false);
  });
});
