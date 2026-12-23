import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { failed, pick, priceNotes, rowsOf, searchRows, stateText, type TestData, type TestJudge, type TestState } from "./testView";

const judge = (st: TestState, drop: number | null, over: Partial<TestJudge> = {}): TestJudge => ({
  st, ok: [true, null, false], v: ["12年", "確認できない", "高"], no: drop == null ? "配当の額が取れない" : null,
  t: drop == null ? null : { dv: 40, src: "company", y: 4, floor: false, px: 1000, drop, now: 4.1, months: 60 }, per: 0.8, pbr: 1.2, cheap: true, hold: [], since: "2026-12-23", ...over });
const stock = (code: string, name = code) => ({ code, name }) as unknown as Stock;
const data = (stocks: Record<string, TestJudge>): TestData => ({ conditions: ["A", "B", "C"], rules: { years: 5, top_pct: 10, min_yield: 3, near_pct: 5, crash_3y: 30, crash_1y: 25, min_grow: 5 }, stocks });

describe("ピックアップのタブ", () => {
  it("状態で選び、目安に対して安い順に並べる。目安のないものは最後", () => {
    const rows = rowsOf(["1", "2", "3", "4", "9"].map((c) => stock(c)), data({ 1: judge("wait", null), 2: judge("wait", 20), 3: judge("wait", 8), 4: judge("buy", -3) }));
    expect(rows).toHaveLength(4);   // 判定のない銘柄は、出さない
    expect(pick(rows, "wait").map((r) => r.s.code)).toEqual(["3", "2", "1"]);
    expect(pick(rows, "buy").map((r) => r.s.code)).toEqual(["4"]);
  });
  it("全角・半角・空白の違いを無視して探す", () => {
    const rows = rowsOf([stock("4746", "ＴＤＣ　ソフト"), stock("8058", "三菱商事")], data({ 4746: judge("near", 2), 8058: judge("ng", 2) }));
    expect(searchRows(rows, "tdcソフト").map((r) => r.s.code)).toEqual(["4746"]);
    expect(searchRows(rows, "80").map((r) => r.s.code)).toEqual(["8058"]);
    expect(searchRows(rows, " ")).toEqual([]);
  });
  it("説明の文", () => {
    expect(priceNotes(judge("buy", -4.5))).toEqual(["目安株価より4.5%安い", "PERは過去の中央値の0.80倍、PBRは過去の中央値の1.20倍"]);
    expect(priceNotes(judge("near", 2))[0]).toBe("あと2.0%下がると、目安株価に届く");
    expect([stateText(judge("wait", null)), stateText(judge("wait", 9)), stateText(judge("buy", -1))]).toEqual(["目安を出せない", "まだ安くない", "買い時"]);
    expect(priceNotes(judge("wait", null))).toEqual(["目安株価を出せません: 配当の額が取れない"]);
    expect(priceNotes(judge("wait", -1, { per: null, pbr: null, cheap: null }))[1]).toContain("確かめられない");
    expect(priceNotes(judge("wait", -1, { hold: ["増配が遅い(5年で年2.0%)"] }))[2]).toBe("増配が遅い(5年で年2.0%)ので、買い時にしない");
    expect(failed(judge("ng", 1), ["A", "B", "C"])).toEqual(["B: 確認できない", "C: 高"]);
  });
  it.skipIf(!existsSync("public/data/test_view.json"))("データの形(pipeline/testview.py)と、買い時の条件", () => {
    const d = JSON.parse(readFileSync("public/data/test_view.json", "utf-8")) as TestData;
    for (const [code, j] of Object.entries(d.stocks)) {
      expect(j.ok, code).toHaveLength(d.conditions.length);
      expect(j.v, code).toHaveLength(d.conditions.length);
      expect(j.t === null, code).toBe(j.no !== null);
      if (j.st !== "ng") expect(j.ok.every((x) => x === true), code).toBe(true);
      if (j.st === "buy") { expect(j.t!.drop, code).toBeLessThanOrEqual(0); expect(j.cheap, code).toBe(true); expect(j.hold, code).toEqual([]); }
    }
  });
});
