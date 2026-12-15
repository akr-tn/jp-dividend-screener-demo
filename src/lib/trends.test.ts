import { describe, expect, it } from "vitest";
import type { Trend } from "../types";
import { axisRange, compactYen, hasValues, pct1, perShare, times } from "./trends";

const row = (o: Partial<Trend>): Trend => ({ year: 2024, period_end: "2024-03-31", ...o } as Trend);

describe("推移のグラフの表示", () => {
  it("compactYen: 兆・億で、符号つき", () => {
    expect(compactYen(1.1e13)).toBe("11.0兆");
    expect(compactYen(3.81e12)).toBe("3.81兆");
    expect(compactYen(-1.95e12)).toBe("−1.95兆");
    expect(compactYen(1500e8)).toBe("1,500億");
    expect(compactYen(-34e8)).toBe("−34億");
    expect(compactYen(5000)).toBe("5,000");
    expect(compactYen(0)).toBe("0");
  });
  it("比率・倍率・1株の表示", () => {
    expect(pct1(12.34)).toBe("12.3%");
    expect(times(24.55)).toBe("24.6倍");
    expect(perShare(312.7)).toBe("313円");
    expect(perShare(52)).toBe("52.0円");
  });
  it("hasValues: 値が1つでもあるか(nullだけの系列は、出さない)", () => {
    expect(hasValues([row({ roe: null }), row({ roe: 8 })], "roe")).toBe(true);
    expect(hasValues([row({ roe: null }), row({})], "roe")).toBe(false);
    expect(hasValues([], "roe")).toBe(false);
  });
  it("axisRange: 棒グラフは0を含む。マイナスだけでも、0の線まで", () => {
    const pos = axisRange([10, 20], true);
    expect(pos.lo).toBe(0);
    expect(pos.hi).toBeGreaterThan(20);
    const neg = axisRange([-10, -5], true);
    expect(neg.hi).toBe(0);
    expect(neg.lo).toBeLessThan(-10);
    const line = axisRange([30, 50], false);   // 折れ線だけなら、0を含めない
    expect(line.lo).toBeGreaterThan(0);
    expect(axisRange([5, 5], false).hi).toBeGreaterThan(5);   // 全部同じ値でも、幅を持たせる
  });
});
