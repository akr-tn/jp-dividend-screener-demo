import { describe, expect, it } from "vitest";
import type { Position } from "./holdings";
import { dividendCalendar } from "./divCalendar";

const pos = (name: string, kind: Position["kind"], after: number | null, cal: [number, number][] | undefined): Position => {
  const m = { div_cal: cal };
  return { name, kind, dividendAfterTax: after, stock: kind === "stock" ? { metrics: m } : undefined, etf: kind === "etf" ? { metrics: m } : undefined } as unknown as Position;
};

describe("配当カレンダー", () => {
  it("年間配当(税引後)を、月ごとの割合で割り振る。合計は、年間配当と同じ", () => {
    const c = dividendCalendar([pos("A", "stock", 1000, [[3, 30], [9, 10]])], "ex");
    expect(c.months[2].amount).toBeCloseTo(750); expect(c.months[8].amount).toBeCloseTo(250);
    expect(c.total).toBeCloseTo(1000);
  });
  it("受け取りの月(目安)は、日本株を3か月ずらす(12月を越えたら翌年の月)。米国は、ずらさない", () => {
    const jp = dividendCalendar([pos("A", "stock", 1000, [[3, 1], [11, 1]])], "pay");
    expect(jp.months[5].amount).toBeCloseTo(500);   // 3月 → 6月
    expect(jp.months[1].amount).toBeCloseTo(500);   // 11月 → 2月
    const us = dividendCalendar([pos("V", "etf", 600, [[3, 1], [6, 1], [9, 1], [12, 1]])], "pay");
    expect([3, 6, 9, 12].map((m) => Math.round(us.months[m - 1].amount))).toEqual([150, 150, 150, 150]);
  });
  it("月の中の銘柄は、権利落ちの月と受け取りの月(目安)を持つ。どちらの見方でも同じ", () => {
    const jp = [pos("A", "stock", 1000, [[11, 1]])];
    const pay = dividendCalendar(jp, "pay").months[1].items[0];   // 11月の権利落ち → 2月に受け取り
    expect([pay.exMonth, pay.payMonth]).toEqual([11, 2]);
    const ex = dividendCalendar(jp, "ex").months[10].items[0];
    expect([ex.exMonth, ex.payMonth]).toEqual([11, 2]);
    const us = dividendCalendar([pos("V", "etf", 600, [[6, 1]])], "pay").months[5].items[0];
    expect([us.exMonth, us.payMonth]).toEqual([6, 6]);
  });
  it("月の情報がない銘柄は、unknownに入れる。配当がない銘柄は、数えない", () => {
    const c = dividendCalendar([pos("A", "stock", 1000, undefined), pos("B", "stock", null, [[3, 1]]), pos("C", "stock", 0, [[3, 1]])], "ex");
    expect(c.unknown.map((p) => p.name)).toEqual(["A"]); expect(c.total).toBe(0);
  });
  it("月の中の銘柄は、額の大きい順", () => {
    const c = dividendCalendar([pos("小", "stock", 100, [[6, 1]]), pos("大", "stock", 900, [[6, 1]])], "ex");
    expect(c.months[5].items.map((i) => i.name)).toEqual(["大", "小"]);
  });
});
