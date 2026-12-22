/** グラフ共通の寸法(viewBox基準) */
export const W = 480;
export const H = 200;
export const PAD = { l: 40, r: 8, t: 8, b: 20 };

/** x座標の並び(左から右)のうち、x にいちばん近いものの番号。空なら -1。同じ距離なら、左(小さい番号)を選ぶ */
export function nearestIndex(xs: number[], x: number): number {
  let best = -1, bd = Infinity;
  xs.forEach((v, i) => { const d = Math.abs(v - x); if (d < bd) { bd = d; best = i; } });
  return best;
}

/** 推移の値と基準線の値から、縦軸の範囲(上下に8%の余白)。背景の帯は、範囲に含めない(はみ出す分は、切る) */
export function yRange(ys: number[], refs: number[] = []): { lo: number; hi: number } {
  let lo = Math.min(...ys, ...refs), hi = Math.max(...ys, ...refs);
  const pad = (hi - lo) * 0.08 || 1;
  return { lo: lo - pad, hi: hi + pad };
}
