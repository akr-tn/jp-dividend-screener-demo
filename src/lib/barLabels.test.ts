import { describe, expect, it } from "vitest";
import { pickLabels } from "./barLabels";

const xs = (n: number, bw: number) => Array.from({ length: n }, (_, i) => i * bw + bw / 2);

describe("pickLabels", () => {
  it("shows everything when there is room", () => {
    expect(pickLabels(xs(10, 40), 30).size).toBe(10);
  });
  it("thins to every other bar from the newest, and never overlaps", () => {
    const c = xs(25, 18.6), got = pickLabels(c, 31);
    expect(got.has(24)).toBe(true);                       // 最新は、必ず出る
    expect([...got].sort((a, b) => a - b)).toEqual([0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24]);
    const s = [...got].sort((a, b) => a - b);
    for (let k = 1; k < s.length; k++) expect(c[s[k]] - c[s[k - 1]]).toBeGreaterThanOrEqual(31);
  });
  it("keeps the priority bars first, and drops a neighbour that would overlap", () => {
    const c = xs(25, 18.6), got = pickLabels(c, 31, [24, 5, 6]);   // 5と6は隣どうし: 先の5を残し、6は落とす
    expect(got.has(24) && got.has(5) && !got.has(6)).toBe(true);
  });
  it("ignores out-of-range priorities and handles empty input", () => {
    expect(pickLabels([], 10, [3]).size).toBe(0);
    expect(pickLabels(xs(3, 40), 30, [9, -1]).size).toBe(3);
  });
});
