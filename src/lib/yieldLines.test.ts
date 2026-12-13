import { describe, expect, it } from "vitest";
import type { Point } from "../types";
import { quantile, sigmaInfo, yieldGuideLines } from "./yieldLines";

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
  it("目安ラインのほかに、上位10%・5%を、高い順に出す", () => {
    const buy = quantile(ys, 0.8)!;
    const lines = yieldGuideLines(pts(ys), 5, buy);
    expect(lines.map((l) => l.label)).toEqual(["平均", "目安ライン", "上位10%", "上位5%"]);
    const vals = lines.slice(1).map((l) => l.value);
    expect(vals).toEqual([...vals].sort((a, b) => a - b));            // 上位の割合が小さいほど、高い利回り
    expect(lines[1].value).toBe(buy);                                // 目安(20%)は、計算済みの値をそのまま使う
    expect(lines[2].value).toBeCloseTo(quantile(ys, 0.9)!, 10);
    expect(lines[3].value).toBeCloseTo(quantile(ys, 0.95)!, 10);
  });
  it("目安ラインがないとき(履歴が短いなど)は、平均だけ", () => {
    expect(yieldGuideLines(pts(ys), 5, null).map((l) => l.label)).toEqual(["平均"]);
    expect(yieldGuideLines(pts(ys), null, undefined).map((l) => l.label)).toEqual(["平均"]);   // 平均は、推移から出す
    expect(yieldGuideLines([], null, null)).toEqual([]);
  });
  it("利回りがほぼ一定で、目安より高い線が作れないときは、出さない", () => {
    const flat = Array.from({ length: 30 }, () => 3);
    expect(yieldGuideLines(pts(flat), 3, 3).map((l) => l.label)).toEqual(["平均", "目安ライン"]);
  });
});

describe("σの帯(背景)", () => {
  const ys = Array.from({ length: 100 }, (_, i) => 1 + i / 10);   // 1.0〜10.9(平均5.95、σ≒2.89)
  const mean = ys.reduce((a, b) => a + b, 0) / ys.length;
  const sd = Math.sqrt(ys.reduce((a, b) => a + (b - mean) ** 2, 0) / ys.length);
  it("sigmaInfo: 平均・母標準偏差(偏差値と同じ計算)と、平均より上の4つの帯を出す", () => {
    const info = sigmaInfo(pts(ys))!;
    expect(info.mean).toBeCloseTo(mean, 10);
    expect(info.sd).toBeCloseTo(sd, 10);
    expect(info.bands.map((b) => b.label)).toEqual(["平均〜+1σ", "+1σ〜+2σ", "+2σ〜+3σ", "+3σ以上"]);
    expect(info.bands.map((b) => b.from)).toEqual([mean, mean + sd, mean + 2 * sd, mean + 3 * sd]);
    expect(info.bands.map((b) => b.to)).toEqual([mean + sd, mean + 2 * sd, mean + 3 * sd, Infinity]);   // 帯は、すき間なく続く
    expect(info.z).toBeCloseTo((10.9 - mean) / sd, 10);          // いちばん新しい月
  });
  it("帯は、平均から離れるほど、濃い", () => {
    const o = sigmaInfo(pts(ys))!.bands.map((b) => b.opacity);
    expect(o).toEqual([...o].sort((a, b) => a - b));
    expect(new Set(o).size).toBe(4);
  });
  it("点数が24未満、またはばらつきがないときは null", () => {
    expect(sigmaInfo(pts(ys.slice(0, 23)))).toBeNull();
    expect(sigmaInfo(pts(Array(30).fill(3)))).toBeNull();
  });
});

describe("yieldGuideLines の平均", () => {
  const ys = Array.from({ length: 100 }, (_, i) => 1 + i / 10);
  it("背景のσの帯と合わせて、推移の平均を使う(渡された avg は使わない)。利回り5%の線は出さない", () => {
    const lines = yieldGuideLines(pts(ys), 99, quantile(ys, 0.8));
    expect(lines[0].label).toBe("平均");
    expect(lines[0].value).toBeCloseTo(5.95, 10);
    expect(lines.map((l) => l.label)).not.toContain("利回り5%");
  });
  it("推移が24か月未満(σが出せない)ときは、渡された avg を使う", () => {
    expect(yieldGuideLines(pts(ys.slice(0, 10)), 4.2, null)).toEqual([{ value: 4.2, label: "平均" }]);
  });
});
