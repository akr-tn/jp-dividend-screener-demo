import { describe, expect, it } from "vitest";
import { dividendDates, daysUntil, isTseClosed, nextBusinessDay, prevBusinessDay, shortWithWeekday, withWeekday } from "./exDividend";

describe("東証の休業日", () => {
  it("土日・年末年始(12/31・1/1〜1/3)は休み。大納会の12/30と、大発会の1/4は開いている", () => {
    expect(isTseClosed("2027-01-02")).toBe(true);   // 土
    expect(isTseClosed("2027-01-03")).toBe(true);   // 日
    expect(isTseClosed("2026-12-31")).toBe(true);   // 木(平日だが、休業)
    expect(isTseClosed("2026-12-30")).toBe(false);
    expect(isTseClosed("2027-01-04")).toBe(false);
    expect(isTseClosed("2026-01-02")).toBe(true);   // 金(平日だが、休業)
  });
  it("祝日: 成人の日・春分・秋分・ゴールデンウィーク・文化の日", () => {
    expect(isTseClosed("2027-01-11")).toBe(true);   // 成人の日(1月第2月曜)
    expect(isTseClosed("2027-03-22")).toBe(true);   // 春分の日(振替休日。3/21が日曜)
    expect(isTseClosed("2026-09-23")).toBe(true);   // 秋分の日
    expect(isTseClosed("2026-09-22")).toBe(true);   // 国民の休日(敬老の日9/21と秋分の日の間)
    expect(isTseClosed("2027-05-03")).toBe(true);
    expect(isTseClosed("2027-05-04")).toBe(true);
    expect(isTseClosed("2027-05-05")).toBe(true);
    expect(isTseClosed("2027-05-06")).toBe(false);
    expect(isTseClosed("2026-11-03")).toBe(true);   // 文化の日
    expect(isTseClosed("2026-11-24")).toBe(false);  // 勤労感謝の日(11/23月)の翌日は、平日
  });
  it("振替休日: 祝日が日曜なら、次の日が休み", () => {
    expect(isTseClosed("2026-05-06")).toBe(true);   // 5/3(日・憲法記念日)の振替
    expect(isTseClosed("2026-11-23")).toBe(true);
  });
});

describe("営業日の前後", () => {
  it("休みをはさむ", () => {
    expect(prevBusinessDay("2027-01-04")).toBe("2026-12-30");   // 年末年始をまたぐ
    expect(nextBusinessDay("2026-12-30")).toBe("2027-01-04");
    expect(prevBusinessDay("2027-05-06")).toBe("2027-04-30");   // ゴールデンウィーク(5/3〜5/5と週末)をまたぐ
  });
});

describe("権利落ち日から、買う期限と権利確定日", () => {
  it("2027-03-30(火)が権利落ち日 → 買う期限は 3/29(月)、権利確定日は 3/31(水)", () => {
    expect(dividendDates("2027-03-30")).toEqual({ lastBuy: "2027-03-29", exDate: "2027-03-30", record: "2027-03-31" });
  });
  it("権利落ち日が月曜 → 買う期限は、前の金曜", () => {
    expect(dividendDates("2026-12-28")?.lastBuy).toBe("2026-12-25");
  });
  it("権利落ち日が、大発会 → 買う期限は、前年の大納会(12/30)", () => {
    expect(dividendDates("2027-01-04")?.lastBuy).toBe("2026-12-30");
  });
  it("日付がない・形が合わないときは null", () => {
    expect(dividendDates(null)).toBeNull();
    expect(dividendDates("")).toBeNull();
    expect(dividendDates("2027/03/30")).toBeNull();
    expect(dividendDates("2027-13-45")).toBeNull();
  });
});

describe("表示用", () => {
  it("曜日つきの日付と、日数", () => {
    expect(withWeekday("2027-03-29")).toBe("2027/03/29(月)");
    expect(shortWithWeekday("2027-03-31")).toBe("03/31(水)");
    expect(daysUntil("2027-03-29", "2027-03-24")).toBe(5);
    expect(daysUntil("2027-03-29", "2027-03-29")).toBe(0);
    expect(daysUntil("2027-03-29", "2027-03-30")).toBe(-1);
  });
});
