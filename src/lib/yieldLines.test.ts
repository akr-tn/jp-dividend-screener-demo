import { describe, expect, it } from "vitest";
import type { Point } from "../types";
import { avg5Count, avg5y, freqLabel, pointsPerYear, quantile, sigmaInfo, spanYears, yieldGuideLines } from "./yieldLines";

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
  it("既定は、10年(全期間)の4本(平均・目安・上位10%・5%)。10年平均のラベルには年数が入る", () => {
    const lines = yieldGuideLines(monthly(ys), 3, 3.9);
    expect(lines.map((l) => l.label)).toEqual(["10年平均", "目安ライン", "上位10%", "上位5%"]);
    expect(lines[0].value).toBe(3);
    expect(lines[1].value).toBe(3.9);                  // 10年の目安は、計算済みの値をそのまま
  });
  it("5年を選ぶと、直近60か月から出した4本になる(平均・目安・上位10%/5%)", () => {
    const ys5 = Array.from({ length: 60 }, (_, i) => 4 + i / 60);   // 直近5年だけ、少しずつ上がる
    const lines = yieldGuideLines(monthly([...Array.from({ length: 60 }, () => 2), ...ys5]), 3, 3.9, 5);
    expect(lines.map((l) => l.label)).toEqual(["5年平均", "目安ライン", "上位10%", "上位5%"]);
    expect(lines[0].value).toBeCloseTo(ys5.reduce((a, b) => a + b, 0) / 60, 10);
    expect(lines[1].value).toBeCloseTo(quantile(ys5, 0.8)!, 10);     // 5年の目安は、直近60か月の上位20%
    expect(lines[2].value).toBeCloseTo(quantile(ys5, 0.9)!, 10);
    expect(lines[3].value).toBeCloseTo(quantile(ys5, 0.95)!, 10);
  });
  it("履歴が5年以内なら、5年を選んでも、全期間の線のまま(10年の目安をそのまま使う)", () => {
    const short = monthly(ys.slice(0, 60));
    expect(yieldGuideLines(short, 2, 2.5, 5)).toEqual(yieldGuideLines(short, 2, 2.5, 10));
  });
  it("目安ラインがない(履歴が短いなど)ときは、5年でも、平均だけ", () => {
    expect(yieldGuideLines(monthly(ys), 3, null, 5).map((l) => l.label)).toEqual(["5年平均"]);
  });
});

describe("週ごとの推移(米国ETF・米国株)", () => {
  // 2016-01-01 から、7日ごと(約10年=521点)。前半5年は2%、後半5年は4%
  const weekly = (n: number, f: (i: number) => number): Point[] =>
    Array.from({ length: n }, (_, i) => [new Date(Date.UTC(2016, 0, 1) + i * 7 * 86400000).toISOString().slice(0, 10), f(i)] as Point);
  const pts521 = weekly(521, (i) => (i < 261 ? 2 : 4));
  it("pointsPerYear: 点の間隔の中央値で、週ごと(52)と月ごと(12)を見分ける", () => {
    expect(pointsPerYear(pts521)).toBe(52);
    expect(pointsPerYear(pts([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]))).toBe(12);
    expect(pointsPerYear([])).toBe(12);
  });
  it("営業日ごと(土日を除く)は、252点/年。5年は1,260点、σの帯は504点(2年)から", () => {
    const daily = (n: number, f: (i: number) => number): Point[] => {
      const out: Point[] = []; const d = new Date("2016-12-01T00:00:00Z");
      while (out.length < n) { if (d.getUTCDay() !== 0 && d.getUTCDay() !== 6) out.push([d.toISOString().slice(0, 10), f(out.length)]); d.setUTCDate(d.getUTCDate() + 1); }
      return out;
    };
    const d2500 = daily(2500, (i) => (i < 1240 ? 2 : 4));
    expect(pointsPerYear(d2500)).toBe(252);
    expect(freqLabel(d2500)).toBe("日ごと");
    expect(freqLabel(pts521)).toBe("週ごと");
    expect(freqLabel([])).toBe("");                                // 点がまだない(読み込み中)ときは、出さない
    expect(freqLabel(pts([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]))).toBe("月末");
    expect(avg5Count(d2500)).toBe(1260);
    expect(avg5y(d2500)).toBe(4);                                  // 直近1,260点は、すべて4
    expect(avg5y(daily(1260, () => 3))).toBeNull();                // 5年ちょうどなら、全期間の平均と同じなので、null
    expect(sigmaInfo(daily(503, (i) => i % 7))).toBeNull();        // 2年(504点)に満たない
    expect(sigmaInfo(daily(504, (i) => i % 7))).not.toBeNull();
  });
  it("avg5y: 直近5年(260点)の平均。履歴が5年以内なら null", () => {
    expect(avg5y(pts521)).toBe(4);
    expect(avg5y(weekly(260, () => 3))).toBeNull();
  });
  it("sigmaInfo: 2年(104点)に満たなければ出さない(月ごとの24点と同じ長さ)", () => {
    expect(sigmaInfo(weekly(103, (i) => 3 + (i % 3)))).toBeNull();
    expect(sigmaInfo(weekly(104, (i) => 3 + (i % 3)))).not.toBeNull();
  });
  it("yieldGuideLines: 5年を選ぶと、直近260点から、平均と目安ラインを出す", () => {
    const lines = yieldGuideLines(pts521, 3, 3.9, 5);
    expect(lines[0]).toEqual({ value: 4, label: "5年平均" });
  });
});
