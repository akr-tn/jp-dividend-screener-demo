import { describe, expect, it } from "vitest";
import { nearestIndex } from "./layout";

describe("nearestIndex", () => {
  it("いちばん近い点の番号を返す", () => {
    expect(nearestIndex([10, 20, 40], 24)).toBe(1);
    expect(nearestIndex([10, 20, 40], 31)).toBe(2);
  });
  it("端の外は、端の点。同じ距離なら左。空なら -1", () => {
    expect(nearestIndex([10, 20, 40], -50)).toBe(0);
    expect(nearestIndex([10, 20, 40], 999)).toBe(2);
    expect(nearestIndex([10, 20], 15)).toBe(0);
    expect(nearestIndex([], 5)).toBe(-1);
  });
});
