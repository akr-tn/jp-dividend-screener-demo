import { describe, expect, it } from "vitest";
import type { Etf } from "../types";
import { defaultEtfDir, sortEtfs } from "./etf";
import { LTV_WARN, PAYOUT_FFO_WARN, ltvHigh, payoutHigh, periodLabel } from "./reitFin";

const mk = (symbol: string, m: { ltv?: number | null; payout_ffo?: number | null }) =>
  ({ symbol, name: symbol, metrics: { ...m } }) as unknown as Etf;

describe("J-REITの財務の近似", () => {
  it("色を変える目安: LTV近似は55%以上、分配金÷FFOは90%より高いとき(仮の値。判定には使わない)", () => {
    expect(LTV_WARN).toBe(55);
    expect(PAYOUT_FFO_WARN).toBe(90);
    expect(ltvHigh(mk("A", { ltv: 55 }))).toBe(true);
    expect(ltvHigh(mk("A", { ltv: 54.9 }))).toBe(false);
    expect(ltvHigh(mk("A", { ltv: null }))).toBe(false);                 // 取れていなければ、色は変えない
    expect(payoutHigh(mk("A", { payout_ffo: 90 }))).toBe(false);          // ちょうど90%は、含まない
    expect(payoutHigh(mk("A", { payout_ffo: 90.1 }))).toBe(true);
    expect(payoutHigh(mk("A", {}))).toBe(false);                          // 古いデータ(項目がない)
  });
  it("決算期の表示: 2026-07-31 → 26年7月期。形が違えば、そのまま", () => {
    expect(periodLabel("2026-07-31")).toBe("26年7月期");
    expect(periodLabel("2025-12-31")).toBe("25年12月期");
    expect(periodLabel(null)).toBe("-");
    expect(periodLabel("不明")).toBe("不明");
  });
  it("並び替え: LTV近似・分配÷FFOは、低い順が初めの向き。取れていないものは、どちらの向きでも末尾", () => {
    expect(defaultEtfDir("ltv")).toBe(1);
    expect(defaultEtfDir("payoutFfo")).toBe(1);
    const rows = [mk("B", { ltv: 52, payout_ffo: 80 }), mk("N", {}), mk("A", { ltv: 44, payout_ffo: 95 }), mk("C", { ltv: 60, payout_ffo: 70 })];
    const syms = (xs: Etf[]) => xs.map((e) => e.symbol);
    expect(syms(sortEtfs(rows, "ltv", 1))).toEqual(["A", "B", "C", "N"]);
    expect(syms(sortEtfs(rows, "ltv", -1))).toEqual(["C", "B", "A", "N"]);
    expect(syms(sortEtfs(rows, "payoutFfo", 1))).toEqual(["C", "B", "A", "N"]);
  });
});
