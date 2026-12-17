import { FINAL_WEIGHT_CHECK, FINAL_WEIGHT_SCORE } from "./finalScore";

/**
 * 一覧(「すべて」「ウォッチ」)の上に出す、判定・総合点(参考)・チェックの基準の説明。
 * 数字は pipeline/scoring.py(しきい値・下限)と pipeline/checklist.py(10項目)の値に、手で合わせている。
 * ずれないように、tests/test_criteria_notes.py が、両方の値を突き合わせる。
 */
export const BUY_NOTE = {
  /** 判定点(0〜100)の区切り。pipeline/scoring.py の THRESHOLD_* */
  tiers: [["候補", "70点以上"], ["条件待ち", "素点は70点以上だが、下の条件で止まっているもの(点は69が上限)"], ["注目", "素点が65〜69点"], ["様子見", "50〜64点"], ["見送り", "50点未満"]] as const,
  stabilityMin: 50,   // STABILITY_MIN
  growthMin: 40,      // GROWTH_MIN
  marketCapOku: 500,  // BUY_MIN_MARKET_CAP(億円)
  cap: 69,            // WARNING_CAP
} as const;

export const FINAL_NOTE = {
  weightScore: Math.round(FINAL_WEIGHT_SCORE * 100),
  weightCheck: Math.round(FINAL_WEIGHT_CHECK * 100),
} as const;

/** チェック項目の名前(データの checklist から取る。取れないときは、空) */
export function checkLabels(stocks: { checklist?: { n: number; label: string }[] }[]): string[] {
  const s = stocks.find((x) => (x.checklist?.length ?? 0) > 0);
  return (s?.checklist ?? []).slice().sort((a, b) => a.n - b.n).map((c) => c.label);
}
