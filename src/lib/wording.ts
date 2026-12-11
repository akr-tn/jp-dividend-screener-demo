import type { Label, Metrics } from "../types";

/**
 * 画面に出す言葉。データ上の判定名(Label: 買い時 / 検討 / 様子見 / 見送り)は変えず、表示だけ言い換える。
 * 過去10年の検証で、買い時スコアは「その後の値上がり」を示すものではなかったため、「買い時」とは呼ばない。
 * 総合スコアは、割安度・安定性・成長性を合わせた点数なので、判定の名前は「候補」「注目」「様子見」「見送り」。
 * さらに、候補(買い時)のうち優良のものを「厳選」と呼ぶ(データ上の判定ではなく、画面で組み合わせる)。
 */
export const LABEL_TEXT: Record<Label, string> = { "買い時": "候補", "検討": "注目", "様子見": "様子見", "見送り": "見送り" };
export const labelText = (l: Label): string => LABEL_TEXT[l];

/** 画面に出す5段階。厳選 = 候補(買い時)かつ優良 */
export type Tier = "厳選" | "候補" | "注目" | "様子見" | "見送り";
export const tierOf = (s: { signal: { label: Label }; quality: boolean }): Tier =>
  s.signal.label === "買い時" && s.quality ? "厳選" : LABEL_TEXT[s.signal.label] as Tier;

/** 目安の水準(買い時利回り・買い時株価)の呼び方 */
export const GUIDE = { yield: "目安利回り", price: "目安株価", line: "目安ライン", score: "総合スコア", column: "総合" } as const;

export interface CauseBadge { key: "increase" | "drop"; text: string; title: string; weak: boolean }

/**
 * 利回りが高く見える理由のバッジ。①増配で配当が増えた ②株価が大きく下がった(業績悪化・不祥事などの可能性)。
 * ②は、赤字・大幅減益・直近の減配が重なるときは、注意の印(⚠)を付ける。不祥事などの出来事そのものは、判定できない。
 */
export function causeBadges(m: Pick<Metrics, "yield_cause" | "price_chg_1y" | "div_chg_fy" | "drawdown_3y" | "drop_weak">): CauseBadge[] {
  const out: CauseBadge[] = [];
  const c = m.yield_cause;
  if (c === "increase" || c === "both") {
    out.push({ key: "increase", text: m.div_chg_fy == null ? "増配" : `増配+${Math.round(m.div_chg_fy)}%`, weak: false,
      title: `直近の決算期の配当が、前の期より${m.div_chg_fy == null ? "" : `${m.div_chg_fy.toFixed(1)}%`}増えました(10%以上で表示)` });
  }
  if (c === "drop" || c === "both") {
    const parts = [m.price_chg_1y != null ? `1年で${m.price_chg_1y.toFixed(1)}%` : null,
      m.drawdown_3y != null ? `3年の高値から${m.drawdown_3y.toFixed(1)}%` : null].filter(Boolean).join("、");
    const worst = Math.min(...[m.price_chg_1y, m.drawdown_3y].filter((v): v is number => v != null));
    out.push({ key: "drop", text: (Number.isFinite(worst) ? `急落${Math.round(worst)}%` : "急落") + (m.drop_weak ? "⚠" : ""), weak: !!m.drop_weak,
      title: `株価が大きく下がっています(${parts}。1年で-25%以下、または3年の高値から-30%以下で表示)。` + (m.drop_weak
        ? "赤字・大幅な減益・直近の減配のいずれかが重なっており、業績の悪化による下落の可能性があります。"
        : "業績や配当に大きな悪化は見えませんが、不祥事などの出来事は判定できません。原因を確認してください。") });
  }
  return out;
}

export const DISCLAIMER =
  "総合スコアは、割安度・安定性・成長性を、過去の数字から機械的に採点した目安です。過去の検証でも、割安度の指標が、その後の値上がりを示したわけではありません(安定性・成長性の決算の指標は、検証できていません)。投資助言ではありません。";
