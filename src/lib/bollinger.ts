import type { Point } from "../types";

/** ボリンジャーバンドの1点(日付ごとの、移動平均と、上下の線) */
export interface BbPoint { date: string; mid: number; upper: number; lower: number; sd: number }

/** 標準の設定: 20本の移動平均と、標準偏差の2倍(±2σ)。ここでは、株価の推移が週足なので、20週 */
export const BB_PERIOD = 20;
export const BB_K = 2;

/**
 * ボリンジャーバンド。各時点で、直近 period 本の終値の平均(mid)と、母標準偏差(sd。ボリンジャーの標準)を出し、
 * mid ± k×sd を上下の線にする。period 本に満たない先頭は出さない(その分、帯は、少し遅れて始まる)。
 */
export function bollinger(points: Point[], period = BB_PERIOD, k = BB_K): BbPoint[] {
  if (period < 2 || points.length < period) return [];
  const out: BbPoint[] = [];
  for (let i = period - 1; i < points.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += points[j][1];
    const mid = sum / period;
    let ss = 0;
    for (let j = i - period + 1; j <= i; j++) ss += (points[j][1] - mid) ** 2;
    const sd = Math.sqrt(ss / period);
    out.push({ date: points[i][0], mid, upper: mid + k * sd, lower: mid - k * sd, sd });
  }
  return out;
}

/** いちばん新しい終値が、帯のどこにあるか。z=移動平均から何σか、b=%b(0=下の線、1=上の線、帯が広がらないときは null) */
export function bbPosition(points: Point[], bb: BbPoint[]): { z: number | null; b: number | null } {
  const last = bb[bb.length - 1];
  if (!last || !points.length) return { z: null, b: null };
  const price = points[points.length - 1][1];
  return {
    z: last.sd > 0 ? (price - last.mid) / last.sd : null,
    b: last.sd > 0 ? (price - last.lower) / (last.upper - last.lower) : null,
  };
}
