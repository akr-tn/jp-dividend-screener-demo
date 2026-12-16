import { describe, expect, it } from "vitest";
import { arcPath, colorOf, orderedSlices, PIE_COLORS, PIE_OTHER, pieSlices } from "./pie";

const rows = (...ws: number[]) => ws.map((w, i) => ({ label: "L" + i, weight: w }));

describe("pieSlices", () => {
  it("比率の大きい順に、12時から時計回りの角度をつける。合計が1でなくても、1に取り直す", () => {
    const s = pieSlices([{ label: "B", weight: 1 }, { label: "A", weight: 3 }]);
    expect(s.map((x) => x.label)).toEqual(["A", "B"]);
    expect(s[0]).toMatchObject({ from: 0, to: 0.75, color: PIE_COLORS[0] });
    expect(s[1]).toMatchObject({ from: 0.75, to: 1, color: PIE_COLORS[1] });
  });
  it("9項目以上は、小さいほうを「その他」(グレー)にまとめる", () => {
    const s = pieSlices(rows(10, 9, 8, 7, 6, 5, 4, 3, 2, 1));
    expect(s).toHaveLength(8);
    expect(s[7]).toMatchObject({ label: "その他", color: PIE_OTHER });
    expect(s[7].weight).toBe(3 + 2 + 1);                 // 先頭の7項目は色つき、残りの3項目が「その他」
    expect(s[7].to).toBe(1);
  });
  it("比率0以下の項目は除く。空・合計0なら、何も出さない", () => {
    expect(pieSlices(rows(1, 0, -2))).toHaveLength(1);
    expect(pieSlices([])).toEqual([]);
    expect(pieSlices(rows(0, 0))).toEqual([]);
  });
});

describe("colorOf", () => {
  it("一覧の色は、円グラフと同じ。「その他」にまとめた項目は、グレー", () => {
    const r = rows(10, 9, 8, 7, 6, 5, 4, 3, 2, 1);
    const c = colorOf(r);
    expect(c.get("L0")).toBe(PIE_COLORS[0]);
    expect(c.get("L9")).toBe(PIE_OTHER);
    expect(c.get("L7")).toBe(PIE_OTHER);                 // 8番目以降は「その他」
    expect(c.get("L6")).toBe(PIE_COLORS[6]);
  });
});

describe("arcPath", () => {
  it("12時から時計回り。半周を超えると、large-arc になる", () => {
    expect(arcPath(60, 60, 50, 0, 0.25)).toBe("M60 60L60.00 10.00A50 50 0 0 1 110.00 60.00Z");
    expect(arcPath(60, 60, 50, 0, 0.75)).toContain("A50 50 0 1 1");
  });
});

describe("orderedSlices", () => {
  it("与えた順・色のまま、12時から時計回りに。0以下は除く。合計は1に取り直す", () => {
    const s = orderedSlices([{ label: "A", weight: 1, color: "#111" }, { label: "Z", weight: 0, color: "#222" }, { label: "B", weight: 3, color: "#333" }]);
    expect(s.map((x) => x.label)).toEqual(["A", "B"]);          // 大きい順には並べ替えない
    expect(s[0]).toMatchObject({ from: 0, to: 0.25, color: "#111" });
    expect(s[1]).toMatchObject({ from: 0.25, to: 1, color: "#333" });
    expect(orderedSlices([])).toEqual([]);
  });
});
