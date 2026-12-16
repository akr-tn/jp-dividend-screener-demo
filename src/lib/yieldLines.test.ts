import { describe, expect, it } from "vitest";
import type { Point } from "../types";
import { avg5y, quantile, sigmaInfo, spanYears, yieldGuideLines } from "./yieldLines";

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

describe("5年平均・線の選択", () => {
  // 2016-01〜2025-12 の月末(120点)。前半5年は2%、後半5年は4%(10年平均3%、5年平均4%)
  const monthly = (vs: number[]): Point[] => vs.map((v, i) => [new Date(Date.UTC(2016, i + 1, 0)).toISOString().slice(0, 10), v]);
  const ys = [...Array.from({ length: 60 }, () => 2), ...Array.from({ length: 60 }, () => 4)];
  it("avg5y: 直近60か月の平均。履歴が5年以内なら null", () => {
    expect(avg5y(monthly(ys))).toBe(4);
    expect(avg5y(monthly(ys.slice(0, 60)))).toBeNull();
    expect(avg5y([])).toBeNull();
  });
  it("spanYears: 推移の期間(年)", () => {
    expect(spanYears(monthly(ys))).toBe(10);
    expect(spanYears([])).toBe(0);
  });
  it("既定は、10年の4本(平均・目安・上位10%・5%)だけ。5年は出さない。10年平均のラベルには年数が入る", () => {
    const lines = yieldGuideLines(monthly(ys), 3, 3.9);
    expect(lines.map((l) => l.label)).toEqual(["10年平均", "目安ライン", "上位10%", "上位5%"]);
    expect(lines[0].value).toBe(3);
  });
  it("5年も出すと、10年の次に5年の4本が出る(ラベルに「10年」「5年」が付く。5年の線は点線)", () => {
    const lines = yieldGuideLines(monthly(ys), 3, 3.9, { y10: true, y5: true });
    const labels = lines.map((l) => l.label);
    expect(labels.slice(0, 2)).toEqual(["10年平均", "10年 目安"]);
    expect(labels).toContain("5年平均");
    expect(labels).toContain("5年 目安");
    const avg5 = lines.find((l) => l.label === "5年平均")!;
    expect(avg5.value).toBe(4);                      // 直近60か月は、ずっと4%
    expect(avg5.dash).toBeTruthy();
    expect(lines.filter((l) => l.label.startsWith("10年")).every((l) => !l.dash)).toBe(true);
  });
  it("5年だけ、10年だけ、どちらも出さない、を選べる", () => {
    const only5 = yieldGuideLines(monthly(ys), 3, 3.9, { y10: false, y5: true }).map((l) => l.label);
    expect(only5.every((l) => l.startsWith("5年"))).toBe(true);
    expect(only5).toContain("5年平均");
    expect(yieldGuideLines(monthly(ys), 3, 3.9, { y10: false, y5: false })).toEqual([]);
  });
  it("履歴が5年以内なら、5年を選んでも出ない(10年の線だけ。ラベルも、そのまま)", () => {
    const short = monthly(ys.slice(0, 60));
    const lines = yieldGuideLines(short, 2, 2.5, { y10: true, y5: true });
    expect(lines.map((l) => l.label)).toEqual(["5年平均", "目安ライン"]);   // 全期間が5年。「10年」「5年」の付いた別の線は出ない
  });
  it("目安ラインがない(履歴が短いなど)ときは、5年の目安・上位も出さない", () => {
    const labels = yieldGuideLines(monthly(ys), 3, null, { y10: true, y5: true }).map((l) => l.label);
    expect(labels).toEqual(["10年平均", "5年平均"]);
  });
});
