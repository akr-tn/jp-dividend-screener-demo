import { describe, expect, it } from "vitest";
import { bigUsd, fmt, price, updatedAt, usd, yen } from "./format";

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
  it("ドル建ての株価と大きな金額", () => {
    expect(usd(158.16)).toBe("$158.16");
    expect(usd(1234.5)).toBe("$1,234.50");
    expect(usd(null)).toBe("-");
    expect(bigUsd(99172016128)).toBe("992億ドル");
    expect(bigUsd(1.2e12)).toBe("1.20兆ドル");
    expect(bigUsd(7.7e9)).toBe("77.0億ドル");
    expect(bigUsd(undefined)).toBe("-");
  });

  it("更新: 取得し終えた時刻があれば日付と時刻、なければ日付だけ", () => {
    expect(updatedAt("2026-12-15", "2026-12-15T16:05+09:00")).toBe("2026-12-15 16:05");
    expect(updatedAt("2026-12-15", null)).toBe("2026-12-15");
    expect(updatedAt("2026-12-15", undefined)).toBe("2026-12-15");
    expect(updatedAt("2026-12-15", "")).toBe("2026-12-15");
    expect(updatedAt("2026-12-15", "壊れた値")).toBe("2026-12-15");
  });
});
