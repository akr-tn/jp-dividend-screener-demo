import { describe, expect, it } from "vitest";
import { rsiNote } from "./TechnicalCard";

describe("rsiNote", () => {
  it("30以下は売られすぎ寄り、70以上は買われすぎ寄り、その間は中間", () => {
    expect(rsiNote(30)).toContain("売られすぎ");
    expect(rsiNote(12)).toContain("売られすぎ");
    expect(rsiNote(70)).toContain("買われすぎ");
    expect(rsiNote(55)).toContain("中間");
  });
  it("値がないときは、ハイフン", () => {
    expect(rsiNote(null)).toBe("-");
    expect(rsiNote(undefined)).toBe("-");
  });
});
