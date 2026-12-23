import type { Stock } from "../types";

/**
 * 配当(利回り・年間配当)の基準。
 *  actual   = 直近12か月に払われた配当(実績。いまの利回り)
 *  forecast = 会社予想。決算短信で発表された今期の予想があればそれ。なければ、Yahoo の予想の年間配当
 */
export type DivBasis = "actual" | "forecast";

export const DIV_BASES: readonly DivBasis[] = ["actual", "forecast"];

export const isDivBasis = (v: unknown): v is DivBasis => DIV_BASES.includes(v as DivBasis);

/** 文中の名前 */
export const DIV_BASIS_LABEL: Record<DivBasis, string> = { actual: "直近12か月", forecast: "会社予想" };
/** ボタンの短い名前(スマホで、折り返さないように) */
export const DIV_BASIS_SHORT: Record<DivBasis, string> = { actual: "12か月", forecast: "会社予想" };
/** ボタンの説明(マウスを乗せたとき) */
export const DIV_BASIS_HELP: Record<DivBasis, string> = {
  actual: "直近12か月に払われた配当(実績)で、利回り・年間配当を見る",
  forecast: "会社の予想の年間配当で、利回り・年間配当を見る。決算短信の予想があればそれ、なければ Yahoo の予想(どちらもない銘柄は、利回りが「-」。年間配当の見込みは、直近12か月で代わりにします)",
};

/** 会社予想の年間配当(円)と利回り(%)。company = 決算短信の値(true)か、Yahoo の予想(false)か */
export const forecastOf = (s: Stock): { dps: number | null; yield: number | null; company: boolean } => {
  const m = s.metrics;
  return m.est_src === "company"
    ? { dps: m.est_dividend ?? null, yield: m.est_yield ?? null, company: true }
    : { dps: m.fwd_dps ?? null, yield: m.fwd_yield ?? null, company: false };
};

/** 予想が、実績と大きく違う疑い(株式分割などで基準がずれている)。Yahoo の予想を使うときだけ(決算短信の値は、取り込みの時点で確かめている) */
export const forecastWarn = (s: Stock): boolean => !forecastOf(s).company && !!s.metrics.fwd_warn;

/** 基準に応じた利回り(%)。会社予想は、取れない銘柄(と、予想を持たない古いデータ)は null(=「-」。値なしとして、絞り込みで除かれ、並び替えでは最後) */
export const yieldFor = (s: Stock, basis: DivBasis): number | null => (basis === "forecast" ? forecastOf(s).yield : s.metrics.yield);

/** 基準に応じた1株の年間配当(円)。取れない銘柄は、直近12か月の実績で代わりにする(年間配当の見込みを、空にしないため。代用したかは usedActual で分かる)。
 *  決算短信の予想が0円(無配予想)のときは、0円のまま */
export const dividendPerShare = (s: Stock, basis: DivBasis): { dps: number; usedActual: boolean } => {
  const ttm = s.metrics.ttm_dividend || 0;
  if (basis === "actual") return { dps: ttm, usedActual: false };
  const f = forecastOf(s);
  return f.dps != null && (f.dps > 0 || (f.company && f.dps === 0)) ? { dps: f.dps, usedActual: false } : { dps: ttm, usedActual: true };
};
