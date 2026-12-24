import { describe, expect, it } from "vitest";
import { areaPoints, dayChange } from "./board";

describe("チャート表示", () => {
  it("前日比は、日足の最後の2点から。足りなければ null", () => {
    expect(dayChange({ f: "2026-12-01", v: [90, 100, 101] })).toBeCloseTo(1);
    expect(dayChange({ f: "2026-12-01", v: [100] })).toBeNull();
    expect(dayChange(undefined)).toBeNull();
  });
  it("点は、左端から右端まで。高い値ほど上(yが小さい)。横ばいは、まん中", () => {
    expect(areaPoints([1, 2])).toBe("0,95 100,10");
    expect(areaPoints([5, 5, 5])).toBe("0,50 50,50 100,50");
    expect(areaPoints([1])).toBe("");
  });
});
