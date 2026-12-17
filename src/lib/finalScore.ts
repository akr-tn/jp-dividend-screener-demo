import type { Stock } from "../types";

/**
 * 総合点(参考) = 判定点(割安度・安定性・成長性から出した点)× 70% + チェックの達成率 × 30%(0〜100)。表示用で、判定(候補・注目など)には使わない。
 * チェックリスト(10項目)は、これまで採点に使っておらず、過去の検証もしていない。70:30は、根拠のある数字ではなく、仮の初期値。
 * 毎日の記録(ライブ検証。判定点とチェックの○×)と、その後の値動き・増配を比べて、割合を決め直す(記録は、どんな割合でも、あとから計算し直せる)。
 */
export const FINAL_WEIGHT_SCORE = 0.7;
export const FINAL_WEIGHT_CHECK = 0.3;

/** チェックの達成率(%) = ○の数 ÷ 判定できた項目(○か×)の数。判定できる項目が1つもなければ null */
export function checkRate(s: Pick<Stock, "checklist">): number | null {
  const known = (s.checklist ?? []).filter((c) => c.ok !== null);
  if (known.length === 0) return null;
  return (known.filter((c) => c.ok === true).length / known.length) * 100;
}

/** 総合点(参考)(整数)。チェックが判定できない銘柄は null */
export function finalScore(s: Pick<Stock, "checklist" | "signal">): number | null {
  const rate = checkRate(s);
  if (rate == null) return null;
  return Math.round(s.signal.score * FINAL_WEIGHT_SCORE + rate * FINAL_WEIGHT_CHECK);
}
