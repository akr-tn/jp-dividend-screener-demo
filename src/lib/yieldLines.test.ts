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

describe("σの線", () => {
  const ys = Array.from({ length: 100 }, (_, i) => 1 + i / 10);   // 1.0〜10.9(平均5.95、σ≒2.89)
  it("sigmaInfo: 平均・母標準偏差・平均+1σ〜3σを出す(偏差値と同じ計算)", () => {
    const info = sigmaInfo(pts(ys))!;
    const mean = ys.reduce((a, b) => a + b, 0) / ys.length;
    const sd = Math.sqrt(ys.reduce((a, b) => a + (b - mean) ** 2, 0) / ys.length);
    expect(info.mean).toBeCloseTo(mean, 10);
    expect(info.sd).toBeCloseTo(sd, 10);
    expect(info.levels.map((l) => l.value)).toEqual([mean + sd, mean + 2 * sd, mean + 3 * sd]);
    expect(info.z).toBeCloseTo((10.9 - mean) / sd, 10);          // いちばん新しい月
  });
  it("最大(10.9)の1.15倍=12.5を超える線は、出さない(shown=false)", () => {
    const info = sigmaInfo(pts(ys))!;
    expect(info.levels.map((l) => l.shown)).toEqual([true, true, false]);   // +3σ=14.6
  });
  it("点数が24未満、またはばらつきがないときは null", () => {
    expect(sigmaInfo(pts(ys.slice(0, 23)))).toBeNull();
    expect(sigmaInfo(pts(Array(30).fill(3)))).toBeNull();
  });
  it("yieldGuideLines(σ): 平均(推移の平均)・目安ライン・平均+1σ・2σ。Yahooの平均は使わない", () => {
    const lines = yieldGuideLines(pts(ys), 99, quantile(ys, 0.75), "sigma");
    expect(lines.map((l) => l.label)).toEqual(["平均", "目安ライン", "平均+1σ", "平均+2σ"]);
    expect(lines[0].value).toBeCloseTo(5.95, 10);
  });
  it("目安ラインがなくても、σの線は出る。履歴が短いと線はなし。初期(mode省略)は上位%", () => {
    expect(yieldGuideLines(pts(ys), 5, null, "sigma").map((l) => l.label)).toEqual(["平均", "平均+1σ", "平均+2σ"]);
    expect(yieldGuideLines(pts(ys.slice(0, 10)), 5, 3, "sigma")).toEqual([]);
    expect(yieldGuideLines(pts(ys), 5, quantile(ys, 0.75)).map((l) => l.label)).toContain("上位20%");
  });
});

describe("利回り5%の線と、σの切り替え", () => {
  const ys = Array.from({ length: 100 }, (_, i) => 3 + i / 40);   // 3.0〜5.5
  it("σのときは、利回り5%の線を出さない(上位%のときだけ)", () => {
    const buy = quantile(ys, 0.75)!;
    expect(yieldGuideLines(pts(ys), 4, buy).map((l) => l.label)).toContain("利回り5%");
    expect(yieldGuideLines(pts(ys), 4, buy, "sigma").map((l) => l.label)).not.toContain("利回り5%");
  });
});

