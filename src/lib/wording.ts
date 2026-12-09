import type { Label } from "../types";

/**
 * 画面に出す言葉。データ上の判定名(Label: 買い時 / 検討 / 様子見)は変えず、表示だけ言い換える。
 * 過去10年の検証で、買い時スコアは「その後の値上がり」を示すものではなかったため、
 * 「買い時」ではなく「割安度の目安」と呼ぶ(判定名のデータは、既存のまま)。
 */
export const LABEL_TEXT: Record<Label, string> = { "買い時": "割安", "検討": "検討", "様子見": "様子見" };
export const labelText = (l: Label): string => LABEL_TEXT[l];

/** 目安の水準(買い時利回り・買い時株価)の呼び方 */
export const GUIDE = { yield: "目安利回り", price: "目安株価", line: "目安ライン", score: "割安度スコア", column: "割安度" } as const;

export const DISCLAIMER =
  "割安度は、過去の利回りなどと比べた機械的な目安です。過去の検証でも、割安の判定が、その後の値上がりを示したわけではありません(投資助言ではありません)。";
