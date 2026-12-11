import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { defaultWatchDir, passCount, sortWatch } from "./watch";

const mk = (code: string, name: string, oks: (boolean | null)[], y: number | null = null, g: number | null = null): Stock =>
  ({ code, name, metrics: { yield: y, buy_yield: g }, checklist: oks.map((ok, i) => ({ n: i + 1, label: "", ok, value: "", note: "" })) }) as unknown as Stock;

const A = mk("8058", "三菱商事", [true, true, true]);
const B = mk("285A", "キオクシアホールディングス", [true, false, null]);
const C = mk("1332", "ニッスイ", [true, true, false]);
const D = mk("9432", "NTT", [true, true, true]);
const rows = [A, B, C, D];
const codes = (xs: Stock[]) => xs.map((s) => s.code);

describe("ウォッチタブの並べ替え", () => {
  it("○の数は、判定できない項目と×を数えない", () => {
    expect([A, B, C].map(passCount)).toEqual([3, 1, 2]);
    expect(passCount({ code: "x", name: "x" } as Stock)).toBe(0);     // 古いデータ(チェックリストなし)
  });
  it("コード順(4桁の文字列順。英字入りは、その位置に入る)。逆順にもできる", () => {
    expect(codes(sortWatch(rows, "code", 1))).toEqual(["1332", "285A", "8058", "9432"]);
    expect(codes(sortWatch(rows, "code", -1))).toEqual(["9432", "8058", "285A", "1332"]);
  });
  it("銘柄名は、五十音順(かなを漢字より前、英字は、かなより前に置く照合)", () => {
    const r = codes(sortWatch(rows, "name", 1));
    expect(r.indexOf("9432")).toBeLessThan(r.indexOf("285A"));          // NTT(英字)が、先頭側
    expect(r.indexOf("285A")).toBeLessThan(r.indexOf("1332"));          // キオクシア < ニッスイ
    expect(codes(sortWatch(rows, "name", -1))).toEqual([...r].reverse());
  });
  it("○の数は、多い順が初期。同じ数は、コード順で揺れない", () => {
    expect(defaultWatchDir("pass")).toBe(-1);
    expect(defaultWatchDir("code")).toBe(1);
    expect(codes(sortWatch(rows, "pass", -1))).toEqual(["8058", "9432", "1332", "285A"]);
    expect(codes(sortWatch(rows, "pass", 1))).toEqual(["285A", "1332", "8058", "9432"]);
  });
  it("利回り順(現在の利回り)。取れない銘柄は、昇順・降順のどちらでも最後", () => {
    const P = mk("1111", "P", [], 3.2, 4.0), Q = mk("2222", "Q", [], 5.1, 3.5), N = mk("3333", "N", [], null, null), R = mk("4444", "R", [], 4.4, 5.0);
    const xs = [P, Q, N, R];
    expect(defaultWatchDir("yield")).toBe(-1);
    expect(codes(sortWatch(xs, "yield", -1))).toEqual(["2222", "4444", "1111", "3333"]);
    expect(codes(sortWatch(xs, "yield", 1))).toEqual(["1111", "4444", "2222", "3333"]);
  });
  it("総合スコア順は、高い順が初期。同じ点は、コード順で揺れない", () => {
    const sc = (code: string, score: number) => ({ ...mk(code, code, []), signal: { score } }) as unknown as Stock;
    const xs = [sc("1111", 55), sc("2222", 72), sc("3333", 55), sc("4444", 40)];
    expect(defaultWatchDir("total")).toBe(-1);
    expect(codes(sortWatch(xs, "total", -1))).toEqual(["2222", "1111", "3333", "4444"]);
    expect(codes(sortWatch(xs, "total", 1))).toEqual(["4444", "1111", "3333", "2222"]);
  });
  it("元の配列を、書き換えない", () => {
    const before = codes(rows);
    sortWatch(rows, "code", 1);
    expect(codes(rows)).toEqual(before);
  });
});
