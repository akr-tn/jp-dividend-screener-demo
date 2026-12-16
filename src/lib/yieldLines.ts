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

/** グラフに出す線の選択(日本株・ETFの詳細で共通。画面のスイッチで変える)。期間ごとに、平均・上位20%(目安)・上位10%・5%の4本 */
export interface LineOpts {
  /** 全期間(最大10年)の4本 */
  y10: boolean;
  /** 直近5年の4本(履歴が5年より長いときだけ) */
  y5: boolean;
}
export const DEFAULT_LINE_OPTS: LineOpts = { y10: true, y5: false };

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
 * 利回りの推移のグラフに出す基準線。期間(10年=全期間・5年=直近60か月)ごとに、平均と、上位20%(目安ライン)・上位10%・5%。
 * 10年の平均は、背景のσの帯と合わせて、推移の月末利回りの平均(点数が足りないときは、渡された avg)。
 * 10年の目安ライン(上位20%)は、計算済みの値 buyYield をそのまま使う。5年のは、直近60か月から、同じ計算で出す。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位10%・5%も出さない(10年・5年とも)。
 * 5年の線を出すときは、どちらの期間の線か分かるように、ラベルの頭に「10年」「5年」を付ける。
 * ラベルは、左側に置く(右側は最新の推移の線が隠れるため。線が近いときの重なりは、LineChart 側でずらす)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined, opts: LineOpts = DEFAULT_LINE_OPTS): RefLine[] {
  const lines: RefLine[] = [];
  const years = spanYears(points);
  const has5 = avg5y(points) != null;
  const both = opts.y5 && has5;   // 5年を出すときだけ、「10年」「5年」を付ける
  if (opts.y10) {
    const mean = sigmaInfo(points)?.mean ?? avg;
    if (mean != null) lines.push({ value: mean, label: years >= 2 ? `${years}年平均` : "平均" });
    if (buyYield != null) {
      lines.push({ value: buyYield, label: both ? "10年 目安" : "目安ライン", color: "var(--good)" });
      pushExtras(lines, points.map((p) => p[1]), buyYield, both ? "10年 " : "", "var(--good)", undefined);
    }
  }
  if (both) {
    const ys5 = points.slice(-AVG5_MONTHS).map((p) => p[1]);
    const mean5 = ys5.reduce((a, b) => a + b, 0) / ys5.length;
    lines.push({ value: mean5, label: "5年平均", color: "var(--fg)", dash: "6 3" });
    const t5 = buyYield == null ? null : quantile(ys5, 0.8);
    if (t5 != null) {
      lines.push({ value: t5, label: "5年 目安", color: "var(--fg)", dash: "6 3" });
      pushExtras(lines, ys5, t5, "5年 ", "var(--fg)", "2 3");
    }
  }
  return lines;
}

/** 目安より高い、上位10%・5%の線を足す(利回りがほぼ一定で、目安より高い線が作れないときは出さない) */
function pushExtras(lines: RefLine[], ys: number[], target: number, prefix: string, color: string, dash: string | undefined) {
  EXTRA_TOPS.forEach((top) => {
    const v = quantile(ys, 1 - top / 100);
    if (v != null && v > target) lines.push({ value: v, label: `${prefix}上位${top}%`, color, faint: true, ...(dash ? { dash } : {}) });
  });
}
