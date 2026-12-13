import { describe, expect, it } from "vitest";
import type { Point } from "../types";
import { bbPosition, bollinger } from "./bollinger";

const pts = (vs: number[]): Point[] => vs.map((v, i) => [`2024-01-${String(i + 1).padStart(2, "0")}`, v]);

describe("bollinger", () => {
  it("20本に満たないときは、出さない。20本目から出す", () => {
    expect(bollinger(pts(Array(19).fill(100)))).toEqual([]);
    const bb = bollinger(pts(Array(25).fill(100)));
    expect(bb).toHaveLength(6);                       // 20本目〜25本目
    expect(bb[0].date).toBe("2024-01-20");
  });
  it("一定の株価は、帯の幅がゼロ(上=中=下)", () => {
    const b = bollinger(pts(Array(20).fill(100)))[0];
    expect(b).toMatchObject({ mid: 100, upper: 100, lower: 100, sd: 0 });
  });
  it("中心は、直近20本の平均。上下は、母標準偏差の2倍", () => {
    const vs = Array.from({ length: 20 }, (_, i) => i + 1);          // 1〜20(平均10.5、母標準偏差≒5.766)
    const b = bollinger(pts(vs))[0];
    expect(b.mid).toBeCloseTo(10.5, 10);
    expect(b.sd).toBeCloseTo(Math.sqrt((20 * 20 - 1) / 12), 10);     // 連続する整数の母分散 (n²−1)/12
    expect(b.upper).toBeCloseTo(10.5 + 2 * b.sd, 10);
    expect(b.lower).toBeCloseTo(10.5 - 2 * b.sd, 10);
  });
  it("窓は、1本ずつ進む(古い値は、外れる)", () => {
    const vs = [...Array(20).fill(10), 30];                           // 21本目で、窓は、最初の10が1つ外れて30が入る
    const bb = bollinger(pts(vs));
    expect(bb).toHaveLength(2);
    expect(bb[1].mid).toBeCloseTo((19 * 10 + 30) / 20, 10);
  });
});

describe("bbPosition", () => {
  const vs = Array.from({ length: 20 }, (_, i) => i + 1);
  it("いまの終値が、移動平均から何σか、帯の中で下から何%か", () => {
    const p = pts(vs), bb = bollinger(p);
    const pos = bbPosition(p, bb);
    expect(pos.z).toBeCloseTo((20 - 10.5) / bb[0].sd, 10);
    expect(pos.b).toBeCloseTo((20 - bb[0].lower) / (bb[0].upper - bb[0].lower), 10);
  });
  it("帯がない、または、幅がゼロのときは null", () => {
    expect(bbPosition(pts([1, 2]), [])).toEqual({ z: null, b: null });
    const flat = pts(Array(20).fill(5));
    expect(bbPosition(flat, bollinger(flat))).toEqual({ z: null, b: null });
  });
});
