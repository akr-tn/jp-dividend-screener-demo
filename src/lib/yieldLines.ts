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

/**
 * 利回りの推移のグラフに出す基準線。平均と、目安ライン(上位25%。計算済みの値 buyYield をそのまま使う)、
 * そして、上位20%・15%・10%のライン(推移の月末利回りから、同じ計算で出す)。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位20%・15%・10%も出さない。
 * ラベルは、左右に、交互に置く(線が近いときに、重ならないように)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined): RefLine[] {
  const lines: RefLine[] = [];
  if (avg != null) lines.push({ value: avg, label: "平均" });
  if (buyYield == null) return lines;
  lines.push({ value: buyYield, label: "目安ライン", color: "var(--good)", left: true });
  const ys = points.map((p) => p[1]);
  EXTRA_TOPS.forEach((top, i) => {
    const v = quantile(ys, 1 - top / 100);
    if (v != null && v > buyYield) lines.push({ value: v, label: `上位${top}%`, color: "var(--good)", left: i % 2 === 1, faint: true });
  });
  return lines;
}
