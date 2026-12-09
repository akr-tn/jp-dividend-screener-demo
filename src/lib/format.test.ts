import { describe, expect, it } from "vitest";
import { fmt, price, yen } from "./format";

describe("format", () => {
  it("null/NaN は - を返す", () => {
    expect(fmt(null)).toBe("-");
    expect(fmt(NaN)).toBe("-");
    expect(price(undefined)).toBe("-");
    expect(yen(null)).toBe("-");
  });
  it("桁数と単位", () => {
    expect(fmt(3.14159, 2, "%")).toBe("3.14%");
    expect(price(4802.5)).toBe("4,802.5円");
    expect(yen(2.5e12)).toBe("2.50兆円");
    expect(yen(3.2e10)).toBe("320億円");
  });
});
