import type { Stock } from "../types";

/**
 * ミックス係数 = PER × PBR。
 * 「PERもPBRも、そこそこ低ければよい」という、グレアム流の割安の見方(元の目安は22.5以下)。
 * 日本株は、PER・PBRがもともと低く、22.5以下が約8割になるので、このアプリでは、10・15・20の3段階で見る。
 * 表示だけで、判定には使わない。赤字(PERなし)・債務超過(PBRがマイナス)は、出さない。
 */
export const MIX_LEVELS = [10, 15, 20] as const;

export function mixCoef(s: Stock): number | null {
  const { per, pbr } = s.metrics;
  if (per == null || pbr == null || !(per > 0) || !(pbr > 0)) return null;
  return per * pbr;
}

/** 1=10以下 / 2=15以下 / 3=20以下 / 0=それより高い・出せない */
export function mixLevel(x: number | null): 0 | 1 | 2 | 3 {
  if (x == null) return 0;
  return x <= MIX_LEVELS[0] ? 1 : x <= MIX_LEVELS[1] ? 2 : x <= MIX_LEVELS[2] ? 3 : 0;
}
