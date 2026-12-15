import type { Trend } from "../types";

/** 推移のグラフの数値の表示。金額は兆・億(符号つき)、比率は%、倍率は倍、1株は円 */
export const compactYen = (v: number): string => {
  const a = Math.abs(v), sign = v < 0 ? "−" : "";
  return a >= 1e12 ? `${sign}${(a / 1e12).toFixed(a >= 1e13 ? 1 : 2)}兆` : a >= 1e8 ? `${sign}${Math.round(a / 1e8).toLocaleString("ja-JP")}億` : `${sign}${Math.round(a).toLocaleString("ja-JP")}`;
};
export const pct1 = (v: number): string => `${v.toFixed(1)}%`;
export const times = (v: number): string => `${v.toFixed(1)}倍`;
export const perShare = (v: number): string => `${v.toFixed(v >= 100 ? 0 : 1)}円`;

/** 値が1つでもある系列か(1つもなければ、その系列は、グラフに出さない) */
export const hasValues = (rows: Trend[], key: keyof Trend): boolean => rows.some((r) => typeof r[key] === "number");

/** 縦軸の範囲。0を必ず含める(棒グラフの基準線)。上下に8%の余白 */
export function axisRange(values: number[], includeZero: boolean): { lo: number; hi: number } {
  let lo = Math.min(...values), hi = Math.max(...values);
  if (includeZero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  const pad = (hi - lo) * 0.08 || 1;
  return { lo: includeZero && lo === 0 ? 0 : lo - pad, hi: includeZero && hi === 0 ? 0 : hi + pad };
}
