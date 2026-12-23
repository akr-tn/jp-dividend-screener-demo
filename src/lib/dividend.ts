import type { Stock } from "../types";

/** 配当の基準。actual=直近12か月の実績、forecast=会社の予想(Yahoo) */
export type DivBasis = "actual" | "forecast";

export const isDivBasis = (v: unknown): v is DivBasis => v === "actual" || v === "forecast";

export const DIV_BASIS_LABEL: Record<DivBasis, string> = { actual: "直近12か月実績", forecast: "予想" };

/** 基準に応じた利回り(%)。予想は、予想が取れない銘柄(と、予想を持たない古いデータ)は null(=「-」。値なしとして、絞り込みで除かれ、並び替えで末尾) */
export const yieldFor = (s: Stock, basis: DivBasis): number | null =>
  basis === "forecast" ? (s.metrics.fwd_yield ?? null) : s.metrics.yield;

/** 基準に応じた1株の年間配当(円)。予想が取れない銘柄は、実績で代わりにする(年間配当の見込みを、空にしないため。代用したかは usedActual で分かる) */
export const dividendPerShare = (s: Stock, basis: DivBasis): { dps: number; usedActual: boolean } => {
  const f = s.metrics.fwd_dps;
  return basis === "forecast" && f != null && f > 0 ? { dps: f, usedActual: false } : { dps: s.metrics.ttm_dividend || 0, usedActual: basis === "forecast" };
};
