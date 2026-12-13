import { describe, expect, it } from "vitest";
import { decodeCsv, findColumns, parseCsv, parseSbi, sectionOf, splitName, toNum } from "./sbi";

describe("CSVの読み取り", () => {
  it("ダブルクォートの中のカンマ・改行・\"\"を読む", () => {
    expect(parseCsv('a,"b,c","d\ne","f""g"\n1,2,3')).toEqual([["a", "b,c", "d\ne", 'f"g'], ["1", "2", "3"]]);
  });
  it("改行は CRLF でも、最後の行に改行がなくても読める", () => {
    expect(parseCsv("a,b\r\n1,2")).toEqual([["a", "b"], ["1", "2"]]);
  });
  it("タブ区切りも読む", () => {
    expect(parseCsv("a\tb\n1\t2")).toEqual([["a", "b"], ["1", "2"]]);
  });
  it("UTF-8 でなければ Shift_JIS として読む(「日本」= 93 FA 96 7B)", () => {
    expect(decodeCsv(new Uint8Array([0x93, 0xfa, 0x96, 0x7b]).buffer)).toBe("日本");
    expect(decodeCsv(new TextEncoder().encode("﻿銘柄").buffer as ArrayBuffer)).toBe("銘柄");
  });
});

describe("数字", () => {
  it("カンマ・円・株・+を除き、△・▲はマイナス、--は null", () => {
    expect(toNum("1,234")).toBe(1234);
    expect(toNum("+1,234.5円")).toBe(1234.5);
    expect(toNum("100株")).toBe(100);
    expect(toNum("△1,000")).toBe(-1000);
    expect(toNum("-12.5")).toBe(-12.5);
    expect(toNum("--")).toBeNull();
    expect(toNum("")).toBeNull();
    expect(toNum("abc")).toBeNull();
    expect(toNum("１，２３４")).toBe(1234);   // 全角
  });
});

describe("見出しの行", () => {
  it("銘柄と数量の列を、言葉から探す(損益・前日比の列は、取得単価・現在値と取り違えない)", () => {
    const c = findColumns(["銘柄(コード)", "取得日", "数量", "取得単価", "現在値", "前日比", "前日比(%)", "損益", "損益(%)", "評価額"]);
    expect(c).toMatchObject({ code: -1, name: 0, qty: 2, cost: 3, costTotal: false, price: 4, value: 9 });
  });
  it("コードの列が別にあるとき", () => {
    expect(findColumns(["銘柄コード", "銘柄名", "保有株数", "取得単価", "現在値", "評価額"])).toMatchObject({ code: 0, name: 1, qty: 2, cost: 3, price: 4, value: 5 });
  });
  it("数量か銘柄がなければ、見出しの行ではない", () => {
    expect(findColumns(["ポートフォリオ一覧"])).toBeNull();
    expect(findColumns(["銘柄", "取得単価"])).toBeNull();
  });
  it("「取得価額」だけのときは、合計の金額として扱う", () => {
    expect(findColumns(["銘柄", "数量", "取得価額", "評価額"])).toMatchObject({ cost: 2, costTotal: true });
  });
});

describe("銘柄の文字", () => {
  it("日本株: 「名前 (コード)」「コード 名前」「コードの列」のどれも読む", () => {
    expect(splitName("トヨタ自動車 (7203)", "", "jp")).toEqual({ code: "7203", name: "トヨタ自動車" });
    expect(splitName("7203 トヨタ自動車", "", "jp")).toEqual({ code: "7203", name: "トヨタ自動車" });
    expect(splitName("トヨタ自動車", "7203", "jp")).toEqual({ code: "7203", name: "トヨタ自動車" });
    expect(splitName("NEXT FUNDS 日経平均高配当(399A)", "", "jp")).toMatchObject({ code: "399A" });
  });
  it("コードがなければ null(名前だけ)", () => {
    expect(splitName("ニッセイ外国株式", "", "fund")).toEqual({ code: null, name: "ニッセイ外国株式" });
  });
  it("米国: ティッカーだけ・名前+(ティッカー)・先頭のティッカー", () => {
    expect(splitName("VYM", "", "us")).toEqual({ code: "VYM", name: "VYM" });
    expect(splitName("バンガード 米国高配当株式ETF (VYM)", "", "us")).toEqual({ code: "VYM", name: "バンガード 米国高配当株式ETF" });
    expect(splitName("HDV iシェアーズ", "", "us")).toEqual({ code: "HDV", name: "iシェアーズ" });
    expect(splitName("Vanguard High Dividend", "VYM", "us")).toEqual({ code: "VYM", name: "Vanguard High Dividend" });
  });
  it("区分の見出し", () => {
    expect(sectionOf("株式(現物/特定預り)", "fund")).toBe("jp");
    expect(sectionOf("投資信託(金額/NISA預り)", "jp")).toBe("fund");
    expect(sectionOf("外国株式(米国)", "jp")).toBe("us");
    expect(sectionOf("ポートフォリオ一覧", "us")).toBe("us");   // 手がかりがなければ、前の区分のまま
  });
});

const SAMPLE = [
  '"ポートフォリオ一覧"',
  '"表示日時","2026/12/13 10:00"',
  "",
  '"株式(現物/特定預り)"',
  '"銘柄(コード)","取得日","数量","取得単価","現在値","前日比","前日比(%)","損益","損益(%)","評価額"',
  '"トヨタ自動車 (7203)","--","100","2,500","2,800","+10","+0.36","30,000","12.0","280,000"',
  '"積水ハウス (1928)","--","200","3,000","3,240","-5","-0.15","48,000","8.0","648,000"',
  '"合計","","","","","","","78,000","","928,000"',
  "",
  '"株式(現物/NISA預り)"',
  '"銘柄(コード)","取得日","数量","取得単価","現在値","前日比","前日比(%)","損益","損益(%)","評価額"',
  '"トヨタ自動車 (7203)","--","100","2,600","2,800","+10","+0.36","20,000","7.7","280,000"',
  "",
  '"投資信託(金額/特定預り)"',
  '"ファンド名","取得日","口数","取得単価","基準価額","前日比","損益","評価額"',
  '"eMAXIS Slim 米国株式(S&P500)","--","1,234,567","15,000","18,000","+30","55,000","2,222,220"',
  "",
  '"外国株式"',
  '"銘柄(ティッカー)","数量","取得単価","現在値","評価額"',
  '"VYM","10","110.5","125.3","1,253"',
].join("\n");

describe("SBIの保有証券CSV(parseSbi)", () => {
  const r = parseSbi(SAMPLE);
  it("区分ごとに、銘柄を読む(合計の行は除く)", () => {
    expect(r.noHeader).toBe(false);
    expect(r.holdings.map((h) => [h.section, h.code, h.qty])).toEqual([
      ["jp", "7203", 100], ["jp", "1928", 200], ["jp", "7203", 100], ["fund", null, 1234567], ["us", "VYM", 10],
    ]);
  });
  it("取得単価・現在値・評価額を、数字で読む", () => {
    expect(r.holdings[0]).toMatchObject({ name: "トヨタ自動車", cost: 2500, price: 2800, value: 280000 });
    expect(r.holdings[3]).toMatchObject({ name: "eMAXIS Slim 米国株式(S&P500)", code: null, value: 2222220 });
    expect(r.holdings[4]).toMatchObject({ code: "VYM", cost: 110.5, price: 125.3 });
  });
  it("数量が読めない行は、取り込まず、skipped に残す", () => {
    const t = SAMPLE.replace('"積水ハウス (1928)","--","200"', '"積水ハウス (1928)","--","--"');
    const q = parseSbi(t);
    expect(q.skipped).toEqual(["積水ハウス"]);
    expect(q.holdings).toHaveLength(4);
  });
  it("見出しがなければ noHeader(別のCSVを選んだ)", () => {
    expect(parseSbi("a,b\n1,2")).toMatchObject({ noHeader: true, holdings: [] });
    expect(parseSbi("")).toMatchObject({ noHeader: true, holdings: [] });
  });
  it("コードの列が別のCSV(見出しが1つの表)", () => {
    const q = parseSbi("銘柄コード,銘柄名,保有株数,取得単価,現在値,評価額\n8593,三菱HCキャピタル,500,900,1100,550000\n");
    expect(q.holdings).toEqual([{ section: "jp", code: "8593", name: "三菱HCキャピタル", qty: 500, cost: 900, price: 1100, value: 550000 }]);
  });
});
