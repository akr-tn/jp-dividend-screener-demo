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
/** 線の基準。"pct"=上位N%(過去の順位)、"sigma"=平均+Nσ(平均からのばらつき) */
export type LineMode = "pct" | "sigma";

/** σの線を出すのに必要な月数(偏差値と同じ) */
export const SIGMA_MIN_POINTS = 24;
/** σの線は、過去の最大値のこの倍までなら出す(それより上は、軸が伸びて推移が潰れるので省く) */
export const SIGMA_MAX_RATIO = 1.15;
export const SIGMAS = [1, 2, 3] as const;

export interface SigmaInfo {
  mean: number;
  sd: number;
  max: number;
  /** 平均+kσ の線。shown=false は、過去の最大を大きく超えるので、グラフには出さない */
  levels: { k: number; value: number; shown: boolean }[];
  /** いまの(いちばん新しい月の)利回りが、平均から何σか */
  z: number | null;
}

/** 推移の月末利回りの平均・標準偏差(母標準偏差。pipeline の偏差値と同じ)と、平均+1σ・2σ・3σ。点数が足りない、ばらつきがなければ null */
export function sigmaInfo(points: Point[]): SigmaInfo | null {
  const ys = points.map((p) => p[1]);
  if (ys.length < SIGMA_MIN_POINTS) return null;
  const mean = ys.reduce((a, b) => a + b, 0) / ys.length;
  const sd = Math.sqrt(ys.reduce((a, b) => a + (b - mean) ** 2, 0) / ys.length);
  if (!(sd > 0)) return null;
  const max = Math.max(...ys);
  return {
    mean, sd, max,
    levels: SIGMAS.map((k) => ({ k, value: mean + k * sd, shown: mean + k * sd <= max * SIGMA_MAX_RATIO })),
    z: (ys[ys.length - 1] - mean) / sd,
  };
}

/**
 * 利回りの推移のグラフに出す基準線。平均と、目安ライン(上位25%。計算済みの値 buyYield をそのまま使う)、
 * そして、上位20%・15%・10%のライン(推移の月末利回りから、同じ計算で出す)。
 * 目安ラインがない(履歴が24か月未満など)ときは、上位20%・15%・10%も出さない。
 * 利回り5%の線は、推移が5%に近い(最小×0.8〜最大×1.25の中)ときだけ出す(目安ラインがなくても出す)。σのときは出さない。
 * ラベルは、左側に置く(右側は最新の推移の線が隠れるため。線が近いときの重なりは、LineChart 側でずらす)
 */
export function yieldGuideLines(points: Point[], avg: number | null | undefined, buyYield: number | null | undefined, mode: LineMode = "pct"): RefLine[] {
  if (mode === "sigma") return sigmaGuideLines(points, buyYield);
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

/**
 * σの基準線: 平均(推移の月末利回りの平均)、目安ライン(上位25%。判定に使う線)、平均+1σ・2σ・3σ。
 * 過去の最大を大きく超える線は出さない(SigmaInfo.levels の shown)。点数が足りないときは、線を出さない。
 */
function sigmaGuideLines(points: Point[], buyYield: number | null | undefined): RefLine[] {
  const info = sigmaInfo(points);
  if (!info) return [];
  const lines: RefLine[] = [{ value: info.mean, label: "平均" }];
  if (buyYield != null) lines.push({ value: buyYield, label: "目安ライン", color: "var(--good)" });
  info.levels.filter((l) => l.shown).forEach((l) => lines.push({ value: l.value, label: `平均+${l.k}σ`, color: "var(--good)", faint: true }));
  return lines;
}
