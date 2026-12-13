import { describe, expect, it } from "vitest";
import type { Point } from "../types";
import { quantile, yieldGuideLines } from "./yieldLines";

const pts = (vs: number[]): Point[] => vs.map((v, i) => [`2020-${String((i % 12) + 1).padStart(2, "0")}-28`, v]);

describe("quantile", () => {
  it("線形補間で出す(Python側と同じ)", () => {
    expect(quantile([1, 2, 3, 4], 0.5)).toBe(2.5);
    expect(quantile([1, 2, 3, 4, 5], 0.75)).toBe(4);
    expect(quantile([1, 2, 3, 4], 0.9)).toBeCloseTo(3.7, 10);
    expect(quantile([], 0.5)).toBeNull();
  });
});

describe("yieldGuideLines", () => {
  const ys = Array.from({ length: 100 }, (_, i) => 1 + i / 10);   // 1.0〜10.9
  it("目安ラインのほかに、上位20%・15%・10%を、高い順に出す", () => {
    const buy = quantile(ys, 0.75)!;
    const lines = yieldGuideLines(pts(ys), 5, buy);
    expect(lines.map((l) => l.label)).toEqual(["平均", "利回り5%", "目安ライン", "上位20%", "上位15%", "上位10%"]);
    const vals = lines.slice(2).map((l) => l.value);
    expect(vals).toEqual([...vals].sort((a, b) => a - b));            // 上位の割合が小さいほど、高い利回り
    expect(lines[2].value).toBe(buy);                                // 25%は、計算済みの値をそのまま使う
    expect(lines[5].value).toBeCloseTo(quantile(ys, 0.9)!, 10);
  });
  it("目安ラインがないとき(履歴が短いなど)は、平均と、(範囲に入っていれば)5%の線だけ", () => {
    expect(yieldGuideLines(pts(ys), 5, null).map((l) => l.label)).toEqual(["平均", "利回り5%"]);   // ys は 1.0〜10.9 なので、5%は範囲内
    expect(yieldGuideLines(pts(ys), null, undefined).map((l) => l.label)).toEqual(["利回り5%"]);
    expect(yieldGuideLines(pts([1.5, 2, 2.4]), 2, null).map((l) => l.label)).toEqual(["平均"]);
  });
  it("利回り5%の線は、推移が5%に近いときだけ出す(最小×0.8〜最大×1.25の中)", () => {
    const has = (vs: number[]) => yieldGuideLines(pts(vs), null, null).some((l) => l.label === "利回り5%" && l.value === 5);
    expect(has([3, 4, 4.5])).toBe(true);        // 最大4.5×1.25=5.6 ≥ 5
    expect(has([3, 3.9])).toBe(false);          // 最大3.9×1.25=4.875 < 5(推移が低く、5%まで軸を広げると、潰れる)
    expect(has([6, 7, 8])).toBe(true);          // 最小6×0.8=4.8 ≤ 5
    expect(has([7, 8])).toBe(false);            // 最小7×0.8=5.6 > 5
    expect(yieldGuideLines([], null, null)).toEqual([]);
  });
  it("利回りがほぼ一定で、目安より高い線が作れないときは、出さない", () => {
    const flat = Array.from({ length: 30 }, () => 3);
    expect(yieldGuideLines(pts(flat), 3, 3).map((l) => l.label)).toEqual(["平均", "目安ライン"]);   // 一定の3%。5%は範囲外
  });
});
