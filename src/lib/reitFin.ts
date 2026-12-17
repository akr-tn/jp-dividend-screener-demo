import type { Etf } from "../types";

/**
 * J-REITの財務の近似(Yahooの決算データから計算)の、目安の線。どちらも、検証していない、仮の値で、買い時・要確認の判定には使わない
 * (表示の色を変えるだけ)。
 */
export const LTV_WARN = 55;        // 有利子負債 ÷ 総資産(%)がこれ以上なら、色を変える
export const PAYOUT_FFO_WARN = 90; // 分配金 ÷ FFOの近似(%)がこれより高ければ、色を変える

export const ltvHigh = (e: Pick<Etf, "metrics">): boolean => (e.metrics.ltv ?? 0) >= LTV_WARN;
export const payoutHigh = (e: Pick<Etf, "metrics">): boolean => (e.metrics.payout_ffo ?? 0) > PAYOUT_FFO_WARN;

/** 決算日(2026-07-31)を、「26年7月期」にする。形が違えば、そのまま返す */
export function periodLabel(d: string | null | undefined): string {
  const m = /^(\d{4})-(\d{2})/.exec(d ?? "");
  return m ? `${m[1].slice(2)}年${Number(m[2])}月期` : (d ?? "-");
}
