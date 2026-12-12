import { describe, expect, it } from "vitest";
import { changeText } from "./QuarterlyCard";

describe("changeText", () => {
  it("両方プラスは増減率、基準がゼロ以下なら区分で出す", () => {
    expect(changeText({ cur: 120, prev: 100, pct: 20, kind: "pct" })).toBe("+20.0%");
    expect(changeText({ cur: 80, prev: 100, pct: -20, kind: "pct" })).toBe("-20.0%");
    expect(changeText({ cur: 5, prev: -3, pct: null, kind: "黒字転換" })).toBe("黒字転換");
    expect(changeText({ cur: -1, prev: 4, pct: null, kind: "赤字転落" })).toBe("赤字転落");
    expect(changeText(null)).toBe("-");
  });
});
