import type { RefLine } from "../components/charts/LineChart";
import type { Point } from "../types";

/** 線形補間の分位点(pipeline/metrics.py の quantile と同じ計算)。空なら null */
export function quantile(values: number[], q: number): number | null {
  if (!values.length) return null;
  const v = [...values].sort((a, b) => a - b);
  const pos = q * (v.length - 1);
  const lo = Math.floor(pos), hi = Math.min(lo + 1, v.length - 1);
  return v[lo] + (v[hi] - v[lo]) * (pos - lo);
}

/** 目安ライン(上位25%)のほかに、グラフへ出す、より厳しいライン。上位の割合が小さいほど、過去に高い利回りだった水準(より割安) */
export const EXTRA_TOPS = [20, 15, 10] as const;

/** 利回りの目標のライン(%)。ほとんどの銘柄で、グラフの範囲に入らないので、推移が近いときだけ出す */
export const FIXED_YIELD = 5;
/** 固定のラインを出す範囲: 推移の最小値×0.8〜最大値×1.25 の中。範囲外だと、軸が広がって、推移が潰れるため出さない */
const FIXED_NEAR = { lo: 0.8, hi: 1.25 };

/**
 * 利回りの推移のグラフに出す基準線。平均と、目安ライン(上位25%。計算済みの値 buyYield をそのまま使う)、
 * そして、上位20%・15%・10%のライン(推移の月末利回りから、同じ計算で出す)。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位20%・15%・10%も出さない。
 * 利回り5%の線は、推移が5%に近い(最小×0.8〜最大×1.25の中)ときだけ出す(目安ラインがなくても出す)。
 * ラベルは、左側に置く(右側は最新の推移の線が隠れるため。線が近いときの重なりは、LineChart 側でずらす)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined): RefLine[] {
  const lines: RefLine[] = [];
  if (avg != null) lines.push({ value: avg, label: "平均" });
  const ys = points.map((p) => p[1]);
  if (ys.length && FIXED_YIELD >= Math.min(...ys) * FIXED_NEAR.lo && FIXED_YIELD <= Math.max(...ys) * FIXED_NEAR.hi) {
    lines.push({ value: FIXED_YIELD, label: `利回り${FIXED_YIELD}%`, color: "var(--mut)", faint: true });
  }
  if (buyYield == null) return lines;
  lines.push({ value: buyYield, label: "目安ライン", color: "var(--good)" });
  EXTRA_TOPS.forEach((top) => {
    const v = quantile(ys, 1 - top / 100);
    if (v != null && v > buyYield) lines.push({ value: v, label: `上位${top}%`, color: "var(--good)", faint: true });
  });
  return lines;
}
