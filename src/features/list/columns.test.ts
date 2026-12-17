import { describe, expect, it } from "vitest";
import { VIEW_COLUMNS } from "./columns";

describe("列の並び", () => {
  it("くわしく: 割安度・安定性・成長性 → 判定 → チェック → 最終スコア(計算の流れの順)→ 権利付き最終日", () => {
    const k = VIEW_COLUMNS.full;
    const at = (key: string) => k.indexOf(key as (typeof k)[number]);
    expect(k.slice(at("valueScore"), at("lastBuy") + 1)).toEqual(["valueScore", "stability", "growth", "buy", "pass", "final", "lastBuy"]);
  });
  it("決算日の列は、ない(詳細ページに書く)", () => {
    expect(VIEW_COLUMNS.full).not.toContain("earnings");
    expect(VIEW_COLUMNS.simple).not.toContain("earnings");
  });
});
