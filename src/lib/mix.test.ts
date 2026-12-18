import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { mixCoef, mixLevel } from "./mix";

const st = (per: number | null, pbr: number | null) => ({ metrics: { per, pbr } }) as unknown as Stock;

describe("ミックス係数(PER×PBR)", () => {
  it("PER×PBR。どちらかが取れない・0以下(赤字・債務超過)なら、出さない", () => {
    expect(mixCoef(st(10, 1.2))).toBeCloseTo(12, 5);
    expect(mixCoef(st(null, 1))).toBeNull();
    expect(mixCoef(st(10, null))).toBeNull();
    expect(mixCoef(st(-5, 1))).toBeNull();
    expect(mixCoef(st(10, -0.3))).toBeNull();
    expect(mixCoef(st(0, 1))).toBeNull();
  });
  it("段階: 10以下=1、15以下=2、20以下=3、それより上・出せない=0(境界は含む)", () => {
    expect(mixLevel(10)).toBe(1);
    expect(mixLevel(10.01)).toBe(2);
    expect(mixLevel(15)).toBe(2);
    expect(mixLevel(15.01)).toBe(3);
    expect(mixLevel(20)).toBe(3);
    expect(mixLevel(20.01)).toBe(0);
    expect(mixLevel(null)).toBe(0);
  });
});
