import { describe, expect, it } from "vitest";
import { changeLevel, chartLine, dayChange } from "./board";

describe("チャート表示", () => {
  it("前日比は、日足の最後の2点から。足りなければ null", () => {
    expect(dayChange({ f: "2026-12-01", v: [90, 100, 101] })).toBeCloseTo(1);
    expect(dayChange({ f: "2026-12-01", v: [100] })).toBeNull();
    expect(dayChange(undefined)).toBeNull();
  });
  it("背景の濃さは、前日比の大きさで4段階(上げ下げは同じ)", () => {
    expect([null, 0, 0.3, -0.5, 1.5, -2.9, 3, -9].map(changeLevel)).toEqual([0, 0, 1, 2, 3, 3, 4, 4]);
  });
  it("折れ線は左端から右端まで、高い値ほど上。目安株価は、値幅の近くにあるときだけ点線にする", () => {
    expect(chartLine([1, 2], null)).toEqual({ points: "0,36.8 100,3.2", targetY: null });
    expect(chartLine([100, 110], 90).targetY).toBe(36.8);
    expect(chartLine([100, 110], 50).targetY).toBeNull();
    expect(chartLine([5, 5, 5], null).points).toBe("0,20 50,20 100,20");
    expect(chartLine([1], 1).points).toBe("");
  });
});
