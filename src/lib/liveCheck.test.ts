import { describe, expect, it } from "vitest";
import { liveTone, liveValue, type LiveCell } from "./notice";

const cell: LiveCell = [20, 20, 5.123, 6.5, -1.26, 2.5, 12.34];

describe("ライブ検証のセルの表示", () => {
  it("値ごとの書式(符号・単位)", () => {
    expect(liveValue(cell, "ret")).toBe("+5.1%");
    expect(liveValue(cell, "tot")).toBe("+6.5%");
    expect(liveValue(cell, "exc")).toBe("-1.3pt");
    expect(liveValue(cell, "cut")).toBe("2.5%");
    expect(liveValue(cell, "inc")).toBe("12.3%");
  });
  it("記録がないときは、-", () => {
    expect(liveValue(null, "ret")).toBe("-");
    expect(liveValue([1, 1, 1, 1, 1, null, null], "cut")).toBe("-");
    expect(liveValue([1, 1, 1, 1, 1, null, null], "inc")).toBe("-");
  });
  it("色づけ: 増えたら良い・減ったら悪い。減配の割合は、0より大きければ悪い", () => {
    expect(liveTone(cell, "ret")).toBe(true);
    expect(liveTone(cell, "exc")).toBe(false);
    expect(liveTone(cell, "cut")).toBe(false);
    expect(liveTone([1, 1, 0, 0, 0, 0, 0], "cut")).toBe(true);
    expect(liveTone([1, 1, 0, 0, 0, 0, 0], "ret")).toBeNull();
    expect(liveTone(cell, "inc")).toBe(true);                         // 増配の割合は、0より大きければ良い
    expect(liveTone([1, 1, 0, 0, 0, 0, 0], "inc")).toBeNull();
    expect(liveTone(null, "ret")).toBeNull();
  });
});
