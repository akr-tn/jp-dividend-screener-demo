import { describe, expect, it } from "vitest";
import { normalizeHoldings } from "./useMyHoldings";

const good = { section: "jp", code: "7203", name: "トヨタ", qty: 100, cost: 2500, price: 2800, value: 280000 };

describe("保存された保有の検証(normalizeHoldings)", () => {
  it("正しい形は、そのまま通す", () => {
    expect(normalizeHoldings({ fileName: "a.csv", savedAt: "2026-12-13", holdings: [good] })).toEqual({ fileName: "a.csv", savedAt: "2026-12-13", holdings: [good] });
  });
  it("形の合わない行は捨て、残りを使う", () => {
    const r = normalizeHoldings({ holdings: [good, { ...good, qty: 0 }, { ...good, section: "xx" }, { ...good, name: 5 }, null, "x"] });
    expect(r?.holdings).toEqual([good]);
    expect(r?.fileName).toBe("");
  });
  it("数字でない項目は null にする", () => {
    expect(normalizeHoldings({ holdings: [{ ...good, cost: "高い", value: NaN }] })?.holdings[0]).toMatchObject({ cost: null, value: null });
  });
  it("1行もなければ null(保存がない扱い)", () => {
    expect(normalizeHoldings({ holdings: [] })).toBeNull();
    expect(normalizeHoldings({})).toBeNull();
    expect(normalizeHoldings(null)).toBeNull();
    expect(normalizeHoldings("x")).toBeNull();
  });
});
