import { describe, expect, it } from "vitest";
import { normalizeLineMode } from "./useYieldLineMode";

describe("normalizeLineMode", () => {
  it("sigma だけσ。それ以外(保存なし・壊れた値)は、上位%", () => {
    expect(normalizeLineMode("sigma")).toBe("sigma");
    expect(normalizeLineMode("pct")).toBe("pct");
    expect(normalizeLineMode(null)).toBe("pct");
    expect(normalizeLineMode("x")).toBe("pct");
  });
});
