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

/** σの帯を出すのに必要な月数(偏差値と同じ) */
export const SIGMA_MIN_POINTS = 24;

/** 平均より上の、σごとの帯(背景に敷く)。濃いほど、平均から離れた、高い利回り */
export const SIGMA_BANDS = [
  { label: "平均〜+1σ", k: 0, opacity: 0.06 },
  { label: "+1σ〜+2σ", k: 1, opacity: 0.12 },
  { label: "+2σ〜+3σ", k: 2, opacity: 0.19 },
  { label: "+3σ以上", k: 3, opacity: 0.27 },
] as const;

export interface SigmaBand { label: string; from: number; to: number; opacity: number }

export interface SigmaInfo {
  mean: number;
  sd: number;
  /** 平均より上の帯(最後の帯の to は無限大) */
  bands: SigmaBand[];
  /** いまの(いちばん新しい月の)利回りが、平均から何σか */
  z: number | null;
}

/** 推移の月末利回りの平均・標準偏差(母標準偏差。pipeline の偏差値と同じ)と、平均+1σ・2σ・3σの帯。点数が足りない、ばらつきがなければ null */
export function sigmaInfo(points: Point[]): SigmaInfo | null {
  const ys = points.map((p) => p[1]);
  if (ys.length < SIGMA_MIN_POINTS) return null;
  const mean = ys.reduce((a, b) => a + b, 0) / ys.length;
  const sd = Math.sqrt(ys.reduce((a, b) => a + (b - mean) ** 2, 0) / ys.length);
  if (!(sd > 0)) return null;
  return {
    mean, sd,
    bands: SIGMA_BANDS.map((b) => ({ label: b.label, from: mean + b.k * sd, to: b.k === 3 ? Infinity : mean + (b.k + 1) * sd, opacity: b.opacity })),
    z: (ys[ys.length - 1] - mean) / sd,
  };
}

/**
 * 利回りの推移のグラフに出す基準線。平均と、目安ライン(上位25%。計算済みの値 buyYield をそのまま使う)、
 * そして、上位20%・15%・10%のライン(推移の月末利回りから、同じ計算で出す)。
 * 平均は、背景のσの帯と合わせて、推移の月末利回りの平均(点数が足りないときは、渡された avg)。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位20%・15%・10%も出さない。
 * ラベルは、左側に置く(右側は最新の推移の線が隠れるため。線が近いときの重なりは、LineChart 側でずらす)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined): RefLine[] {
  const lines: RefLine[] = [];
  const mean = sigmaInfo(points)?.mean ?? avg;
  if (mean != null) lines.push({ value: mean, label: "平均" });
  if (buyYield == null) return lines;
  lines.push({ value: buyYield, label: "目安ライン", color: "var(--good)" });
  const ys = points.map((p) => p[1]);
  EXTRA_TOPS.forEach((top) => {
    const v = quantile(ys, 1 - top / 100);
    if (v != null && v > buyYield) lines.push({ value: v, label: `上位${top}%`, color: "var(--good)", faint: true });
  });
  return lines;
}
