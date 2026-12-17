import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { checkRate, finalScore, FINAL_WEIGHT_CHECK, FINAL_WEIGHT_SCORE } from "./finalScore";
import { defaultFilters, filterStocks, sortStocks } from "./stocks";
import { sortWatch } from "./watch";

type Ok = boolean | null;
const st = (code: string, score: number, oks: Ok[] | null): Stock => ({
  code, name: code, signal: { score, label: "様子見", warnings: [], categories: [], groups: [] },
  checklist: oks && oks.map((ok, i) => ({ n: i + 1, label: `c${i}`, ok, value: "", note: "" })),
  metrics: { nocut_years: 0 },
} as unknown as Stock);
const none = new Set<string>();

describe("総合点(参考)", () => {
  it("割合は 判定点70% + チェック30%", () => {
    expect(FINAL_WEIGHT_SCORE).toBe(0.7);
    expect(FINAL_WEIGHT_CHECK).toBe(0.3);
    expect(FINAL_WEIGHT_SCORE + FINAL_WEIGHT_CHECK).toBeCloseTo(1);
  });
  it("チェックの達成率は、判定できた項目(○か×)だけが分母。判定できる項目がなければ null", () => {
    expect(checkRate(st("1", 50, [true, true, false, null, null]))).toBeCloseTo(66.67, 1);
    expect(checkRate(st("1", 50, [null, null]))).toBeNull();
    expect(checkRate(st("1", 50, null))).toBeNull();
  });
  it("総合点(参考)は、判定点×0.7 + 達成率×0.3 を、四捨五入した整数", () => {
    expect(finalScore(st("1", 80, [true, true, true, true]))).toBe(86);                       // 56 + 30
    expect(finalScore(st("1", 60, [true, false, true, false]))).toBe(57);                     // 42 + 15
    expect(finalScore(st("1", 83, [true, false, false]))).toBe(68);                           // 58.1 + 10 = 68.1
    expect(finalScore(st("1", 0, [false, false]))).toBe(0);
    expect(finalScore(st("1", 100, [true]))).toBe(100);
  });
  it("チェックが判定できない銘柄は、総合点(参考)なし(判定点にはしない)", () => {
    expect(finalScore(st("1", 90, null))).toBeNull();
  });
  it("「総合点(参考) ◯点以上」で絞る(なしの銘柄は、出ない)。0なら絞らない", () => {
    const hi = st("1", 90, [true, true]), lo = st("2", 40, [false, false]), no = st("3", 90, null);
    expect(filterStocks([hi, lo, no], { ...defaultFilters, minFinal: 80 }, none)).toEqual([hi]);
    expect(filterStocks([hi, lo, no], { ...defaultFilters, minFinal: 0 }, none)).toEqual([hi, lo, no]);
  });
  it("総合点(参考)で並べ替える(なしは、どちらの向きでも末尾)", () => {
    const hi = st("1", 90, [true, true]), lo = st("2", 40, [false, false]), no = st("3", 90, null);
    expect(sortStocks([lo, no, hi], "final", -1, none).map((s) => s.code)).toEqual(["1", "2", "3"]);
    expect(sortStocks([lo, no, hi], "final", 1, none).map((s) => s.code)).toEqual(["2", "1", "3"]);
  });
  it("ウォッチの表でも、総合点(参考)で並べ替えられる", () => {
    const a = st("1111", 60, [true, true]), b = st("2222", 90, [false, false]);       // a=72, b=63
    expect(sortWatch([b, a], "final", -1).map((s) => s.code)).toEqual(["1111", "2222"]);
    expect(sortWatch([a, b], "final", 1).map((s) => s.code)).toEqual(["2222", "1111"]);
  });
});
