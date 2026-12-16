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

/** 目安ライン(上位20%)のほかに、グラフへ出す、より厳しいライン。上位の割合が小さいほど、過去に高い利回りだった水準(より割安) */
export const EXTRA_TOPS = [10, 5] as const;

/** σの帯を出すのに必要な月数(偏差値と同じ) */
export const SIGMA_MIN_POINTS = 24;

/** 平均より上の、σごとの帯(背景に敷く)。濃いほど、平均から離れた、高い利回り */
export const SIGMA_BANDS = [
  { label: "平均〜+1σ", k: 0, opacity: 0.12 },
  { label: "+1σ〜+2σ", k: 1, opacity: 0.26 },
  { label: "+2σ〜+3σ", k: 2, opacity: 0.42 },
  { label: "+3σ以上", k: 3, opacity: 0.6 },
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

/** 5年平均に使う月数。これより履歴が長いときだけ、全期間の平均(10年平均)と別の線になる */
export const AVG5_MONTHS = 60;

/** グラフに出す線の選択(日本株・ETFの詳細で共通。画面の切り替えで変える) */
export interface LineOpts {
  /** 全期間(最大10年)の平均 */
  avg: boolean;
  /** 直近5年の平均(履歴が5年より長いときだけ) */
  avg5: boolean;
  /** 目安ライン(上位20%) */
  target: boolean;
  /** 上位10%・5%の線 */
  extra: boolean;
}
export const DEFAULT_LINE_OPTS: LineOpts = { avg: true, avg5: false, target: true, extra: true };

/** 推移の期間(年。四捨五入)。「10年平均」のラベルに使う */
export function spanYears(points: Point[]): number {
  if (points.length < 2) return 0;
  return Math.round((+new Date(points[points.length - 1][0]) - +new Date(points[0][0])) / (365.25 * 86400000));
}

/** 直近5年(60か月)の月末利回りの平均。履歴が5年以内なら null(全期間の平均と同じになるため) */
export function avg5y(points: Point[]): number | null {
  if (points.length <= AVG5_MONTHS) return null;
  const ys = points.slice(-AVG5_MONTHS).map((p) => p[1]);
  return ys.reduce((a, b) => a + b, 0) / ys.length;
}

/**
 * 利回りの推移のグラフに出す基準線。平均と、目安ライン(上位20%。計算済みの値 buyYield をそのまま使う)、
 * そして、上位10%・5%のライン(推移の月末利回りから、同じ計算で出す)。
 * 平均は、背景のσの帯と合わせて、推移の月末利回りの平均(点数が足りないときは、渡された avg)。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位10%・5%も出さない。
 * ラベルは、左側に置く(右側は最新の推移の線が隠れるため。線が近いときの重なりは、LineChart 側でずらす)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined, opts: LineOpts = DEFAULT_LINE_OPTS): RefLine[] {
  const lines: RefLine[] = [];
  const mean = sigmaInfo(points)?.mean ?? avg;
  const years = spanYears(points);
  if (mean != null && opts.avg) lines.push({ value: mean, label: years >= 2 ? `${years}年平均` : "平均" });
  const m5 = avg5y(points);
  if (m5 != null && opts.avg5) lines.push({ value: m5, label: "5年平均", color: "var(--fg)" });
  if (buyYield == null) return lines;
  if (opts.target) lines.push({ value: buyYield, label: "目安ライン", color: "var(--good)" });
  const ys = points.map((p) => p[1]);
  if (opts.extra) EXTRA_TOPS.forEach((top) => {
    const v = quantile(ys, 1 - top / 100);
    if (v != null && v > buyYield) lines.push({ value: v, label: `上位${top}%`, color: "var(--good)", faint: true });
  });
  return lines;
}
