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

/** σの帯を出すのに必要な点数(偏差値と同じ。月ごとなら24点=2年) */
export const SIGMA_MIN_POINTS = 24;

/** 点の間隔: 点と点の間の日数の中央値が、2日以下なら、営業日ごと(1年に約252点)、10日以下なら、週ごと(52点)、そうでなければ、月ごと(12点)。
 *  推移が月末ごと(日本株・J-REIT)か、日ごと(米国ETF・米国株)か(古いデータは、週ごと)で、「5年分」「2年分」の点数が変わるため */
export function pointsPerYear(points: Point[]): number {
  if (points.length < 3) return 12;
  const gaps: number[] = [];
  for (let i = 1; i < points.length; i++) gaps.push((+new Date(points[i][0]) - +new Date(points[i - 1][0])) / 86400000);
  gaps.sort((a, b) => a - b);
  const med = gaps[Math.floor(gaps.length / 2)];
  return med <= 2 ? 252 : med <= 10 ? 52 : 12;
}

/** 点の間隔を、画面に出す言葉にする(グラフのタイトル・説明) */
export function freqLabel(points: Point[]): "日ごと" | "週ごと" | "月末" | "" {
  if (points.length < 3) return "";                   // 点が(まだ)ない・足りないときは、間隔が分からないので、出さない
  const n = pointsPerYear(points);
  return n === 252 ? "日ごと" : n === 52 ? "週ごと" : "月末";
}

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
  if (ys.length < SIGMA_MIN_POINTS * (pointsPerYear(points) / 12)) return null;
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

/** グラフに出す線の期間(日本株・ETFの詳細で共通。画面の切り替えで変える)。10=全期間(最大10年)、5=直近5年(60か月) */
export type LinePeriod = 10 | 5;
export const DEFAULT_LINE_PERIOD: LinePeriod = 10;

/** 推移の期間(年。四捨五入)。「10年平均」のラベルに使う */
export function spanYears(points: Point[]): number {
  if (points.length < 2) return 0;
  return Math.round((+new Date(points[points.length - 1][0]) - +new Date(points[0][0])) / (365.25 * 86400000));
}

/** 直近5年分の点の数(月ごとなら60、週ごとなら260、日ごとなら1,260) */
export const avg5Count = (points: Point[]): number => Math.round(5 * pointsPerYear(points));

/** 直近5年の利回りの平均。履歴が5年以内なら null(全期間の平均と同じになるため) */
export function avg5y(points: Point[]): number | null {
  const n5 = avg5Count(points);
  if (points.length <= n5) return null;
  const ys = points.slice(-n5).map((p) => p[1]);
  return ys.reduce((a, b) => a + b, 0) / ys.length;
}

/**
 * 利回りの推移のグラフに出す基準線。選んだ期間(10年=全期間・5年=直近60か月)の、平均と、上位20%(目安ライン)・上位10%・5%。
 * 10年の平均は、背景のσの帯と合わせて、推移の月末利回りの平均(点数が足りないときは、渡された avg)。
 * 10年の目安ライン(上位20%)は、計算済みの値 buyYield をそのまま使う。5年のは、直近60か月から、同じ計算で出す。
 * 5年を選んでも、履歴が5年以内なら、全期間(=10年と同じ)の線になる。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位10%・5%も出さない。
 * ラベルは、左側に置く(右側は最新の推移の線が隠れるため。線が近いときの重なりは、LineChart 側でずらす)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined, period: LinePeriod = DEFAULT_LINE_PERIOD): RefLine[] {
  const lines: RefLine[] = [];
  const use5 = period === 5 && avg5y(points) != null;
  const pts = use5 ? points.slice(-avg5Count(points)) : points;
  const ys = pts.map((p) => p[1]);
  let mean: number | null | undefined;
  if (use5) mean = ys.reduce((a, b) => a + b, 0) / ys.length;
  else mean = sigmaInfo(points)?.mean ?? avg;
  const years = use5 ? 5 : spanYears(points);
  if (mean != null) lines.push({ value: mean, label: years >= 2 ? `${years}年平均` : "平均" });
  if (buyYield == null) return lines;
  const target = use5 ? quantile(ys, 0.8) : buyYield;
  if (target == null) return lines;
  lines.push({ value: target, label: "目安ライン", color: "var(--good)" });
  EXTRA_TOPS.forEach((top) => {
    const v = quantile(ys, 1 - top / 100);
    if (v != null && v > target) lines.push({ value: v, label: `上位${top}%`, color: "var(--good)", faint: true });
  });
  return lines;
}
