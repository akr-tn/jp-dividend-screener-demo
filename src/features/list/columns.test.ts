import { describe, expect, it } from "vitest";
import { MID_ONLY, VIEW_COLUMNS, WIDE_ONLY, XWIDE_ONLY } from "./columns";

describe("列の並び", () => {
  it("くわしく: 割安度・安定性・成長性 → 判定 → チェック → 総合点(参考)(計算の流れの順)→ 権利付き最終日", () => {
    const k = VIEW_COLUMNS.full;
    const at = (key: string) => k.indexOf(key as (typeof k)[number]);
    expect(k.slice(at("valueScore"), at("lastBuy") + 1)).toEqual(["valueScore", "stability", "growth", "buy", "pass", "final", "lastBuy"]);
  });
  it("かんたんも、判定 → チェック → 総合点(参考)の順(くわしくと同じ)。チェック・総合点(参考)は、幅600px以上だけ", () => {
    const k = VIEW_COLUMNS.simple;
    expect(k.slice(k.indexOf("buy"))).toEqual(["buy", "pass", "final"]);
    expect([...MID_ONLY].sort()).toEqual(["final", "pass"]);
    expect([...MID_ONLY].some((c) => WIDE_ONLY.has(c))).toBe(false);        // 600px以上と、1200px以上の列は、重ならない
  });
  it("減配リスクの列は、くわしくだけ。非減配の右(配当方針・配当性向の手前)で、1900px以上だけ出す", () => {
    const k = VIEW_COLUMNS.full;
    expect(k.slice(k.indexOf("nocut"), k.indexOf("payout") + 1)).toEqual(["nocut", "cutrisk", "policy", "payout"]);
    expect(VIEW_COLUMNS.simple).not.toContain("cutrisk");
    expect([...XWIDE_ONLY].sort()).toEqual(["cutrisk", "policy"]);
  });
  it("決算日の列は、ない(詳細ページに書く)", () => {
    expect(VIEW_COLUMNS.full).not.toContain("earnings");
    expect(VIEW_COLUMNS.simple).not.toContain("earnings");
  });
});
