import type { Stock } from "../types";

/**
 * 配当(利回り・年間配当)の基準。
 *  actual   = 直近12か月に払われた配当(実績。いまの利回り)
 *  fy       = 前期の実績(決算期の通期の配当。確定した値)
 *  est      = 今期の見込み(会社予想があればそれ。なければ 確定分 + 前年同時期の残り の推定)
 *  forecast = Yahoo の予想の年間配当
 */
export type DivBasis = "actual" | "fy" | "est" | "forecast";

export const DIV_BASES: readonly DivBasis[] = ["actual", "fy", "est", "forecast"];

export const isDivBasis = (v: unknown): v is DivBasis => DIV_BASES.includes(v as DivBasis);

/** 文中の名前 */
export const DIV_BASIS_LABEL: Record<DivBasis, string> = { actual: "直近12か月", fy: "前期実績", est: "今期見込み", forecast: "Yahoo予想" };
/** ボタンの短い名前(スマホで、折り返さないように) */
export const DIV_BASIS_SHORT: Record<DivBasis, string> = { actual: "12か月", fy: "前期", est: "今期", forecast: "Yahoo" };
/** ボタンの説明(マウスを乗せたとき) */
export const DIV_BASIS_HELP: Record<DivBasis, string> = {
  actual: "直近12か月に払われた配当(実績)で、利回り・年間配当を見る",
  fy: "前期(直近の確定した決算期)の通期の配当で、利回り・年間配当を見る。確定した値で、増配した直後は、いまより低く出る(前期がない銘柄は、利回りが「-」。年間配当の見込みは、直近12か月で代わりにします)",
  est: "今期の見込みで、利回り・年間配当を見る。会社が決算短信で予想を出していれば、その予想。なければ「今期すでに権利落ちした分 + 去年の同じ時期の残り」の推定(今期が計算できない銘柄は、利回りが「-」。年間配当の見込みは、直近12か月で代わりにします)",
  forecast: "Yahoo の予想の年間配当で、利回り・年間配当を見る(予想が取れない銘柄は、利回りが「-」。年間配当の見込みは、直近12か月で代わりにします)",
};

/** 基準に応じた利回り(%)。直近12か月以外は、取れない銘柄(と、その値を持たない古いデータ)は null(=「-」。値なしとして、絞り込みで除かれ、並び替えでは最後) */
export const yieldFor = (s: Stock, basis: DivBasis): number | null => {
  const m = s.metrics;
  return basis === "fy" ? (m.fy_yield ?? null) : basis === "est" ? (m.est_yield ?? null) : basis === "forecast" ? (m.fwd_yield ?? null) : m.yield;
};

/** 基準に応じた1株の年間配当(円)。取れない銘柄は、直近12か月の実績で代わりにする(年間配当の見込みを、空にしないため。代用したかは usedActual で分かる) */
export const dividendPerShare = (s: Stock, basis: DivBasis): { dps: number; usedActual: boolean } => {
  const m = s.metrics;
  const v = basis === "fy" ? m.fy_dividend : basis === "est" ? m.est_dividend : basis === "forecast" ? m.fwd_dps : undefined;
  return basis !== "actual" && v != null && v > 0 ? { dps: v, usedActual: false } : { dps: m.ttm_dividend || 0, usedActual: basis !== "actual" };
};
