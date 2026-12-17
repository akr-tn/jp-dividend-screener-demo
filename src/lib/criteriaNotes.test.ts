import { describe, expect, it } from "vitest";
import { FINAL_NOTE, checkLabels } from "./criteriaNotes";

describe("基準の説明", () => {
  it("総合点(参考)の割合は、finalScore.ts の値(70:30)", () => {
    expect(FINAL_NOTE.weightScore + FINAL_NOTE.weightCheck).toBe(100);
    expect(FINAL_NOTE.weightScore).toBe(70);
  });
  it("チェックの項目名は、データから、番号順に取る(取れなければ空)", () => {
    expect(checkLabels([{}, { checklist: [] }])).toEqual([]);
    const s = { checklist: [{ n: 2, label: "B" }, { n: 1, label: "A" }] };
    expect(checkLabels([{}, s])).toEqual(["A", "B"]);
  });
});
