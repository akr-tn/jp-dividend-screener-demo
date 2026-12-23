import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { dividendPerShare, isDivBasis, yieldFor } from "./dividend";
import { defaultFilters, filterStocks, sortStocks } from "./stocks";

const mk = (code: string, o: { yield?: number | null; ttm?: number; fwdYield?: number | null; fwdDps?: number | null; warn?: boolean } = {}): Stock =>
  ({
    code, name: `銘柄${code}`, sector: null, size: null, style: null, quality: false,
    metrics: { price: 1000, yield: o.yield === undefined ? 3 : o.yield, ttm_dividend: o.ttm ?? 30, nocut_years: 5, fwd_yield: o.fwdYield, fwd_dps: o.fwdDps, fwd_warn: o.warn },
    signal: { score: 50, label: "検討", warnings: [] },
  }) as unknown as Stock;

describe("配当の基準(実績・予想)", () => {
  it("isDivBasis: 実績・予想だけを通す", () => {
    expect(isDivBasis("actual")).toBe(true);
    expect(isDivBasis("forecast")).toBe(true);
    expect(isDivBasis("x")).toBe(false);
    expect(isDivBasis(undefined)).toBe(false);
  });

  it("yieldFor: 実績は、これまでの利回り。予想は、予想の利回り(取れなければ null)", () => {
    const s = mk("1111", { yield: 3, fwdYield: 4.5 });
    expect(yieldFor(s, "actual")).toBe(3);
    expect(yieldFor(s, "forecast")).toBe(4.5);
    expect(yieldFor(mk("2222", { yield: 3 }), "forecast")).toBeNull();                 // 予想を持たない銘柄(と、予想を持たない古いデータ)
    expect(yieldFor(mk("3333", { yield: 3, fwdYield: null }), "forecast")).toBeNull();
  });

  it("dividendPerShare: 予想が取れない銘柄は、実績で代わりにする(代用は、usedActual で分かる)", () => {
    expect(dividendPerShare(mk("1111", { ttm: 30, fwdDps: 36 }), "forecast")).toEqual({ dps: 36, usedActual: false });
    expect(dividendPerShare(mk("1111", { ttm: 30, fwdDps: 36 }), "actual")).toEqual({ dps: 30, usedActual: false });
    expect(dividendPerShare(mk("2222", { ttm: 30 }), "forecast")).toEqual({ dps: 30, usedActual: true });
    expect(dividendPerShare(mk("3333", { ttm: 30, fwdDps: 0 }), "forecast")).toEqual({ dps: 30, usedActual: true });   // 予想が0円は、取れていないのと同じ
    expect(dividendPerShare(mk("4444", { ttm: 30 }), "actual")).toEqual({ dps: 30, usedActual: false });
  });
});

describe("一覧の最低利回りと並び替えは、基準に従う", () => {
  const A = mk("1111", { yield: 4, fwdYield: 2 });
  const B = mk("2222", { yield: 2, fwdYield: 5 });
  const C = mk("3333", { yield: 3 });   // 予想なし
  const none = new Set<string>();

  it("最低利回り3%: 実績は A・C、予想は B だけ(予想がない銘柄は、除かれる)", () => {
    const f = { ...defaultFilters, minYield: 3 };
    expect(filterStocks([A, B, C], f, none).map((s) => s.code)).toEqual(["1111", "3333"]);
    expect(filterStocks([A, B, C], f, none, none, new Date(), "forecast").map((s) => s.code)).toEqual(["2222"]);
  });

  it("基準が実績(初期値)のとき、これまでと同じ結果", () => {
    expect(filterStocks([A, B, C], defaultFilters, none, none, new Date(), "actual")).toHaveLength(3);
  });

  it("利回りの並び替え: 実績は A→C→B、予想は B→A(予想がない銘柄は、末尾)", () => {
    expect(sortStocks([A, B, C], "yield", -1, none).map((s) => s.code)).toEqual(["1111", "3333", "2222"]);
    expect(sortStocks([A, B, C], "yield", -1, none, "forecast").map((s) => s.code)).toEqual(["2222", "1111", "3333"]);
    expect(sortStocks([A, B, C], "yield", 1, none, "forecast").map((s) => s.code)).toEqual(["1111", "2222", "3333"]);   // 昇順でも、予想なしは末尾
  });
});
