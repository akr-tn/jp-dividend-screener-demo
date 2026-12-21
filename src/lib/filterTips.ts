import type { QualityCriteria } from "../types";
import { LONGTERM } from "./stocks";

/** 絞り込み欄の、各チェックの意味(マウスを載せると出る吹き出し)。判定の基準は、pipeline/scoring.py・screening.json と同じ値 */

export const TIP_BUY =
  "判定が「候補」以上の銘柄だけ(候補かつ優良の「厳選」も含みます)。\n" +
  "候補は、総合スコアが70点以上で、時価総額が500億円以上の銘柄です。\n" +
  "警告(赤字・配当性向100%超・直近の減配など)や、財務の条件に引っかかる銘柄は、点数が70点未満に抑えられ、候補になりません。";

/** 「優良のみ」: 優良の基準は、設定(screening.json の quality)から。取れない場合は、一般的な言い方にする */
export function tipQuality(c?: QualityCriteria): string {
  const head = "優良の基準をすべて満たす銘柄だけ。\n";
  if (!c) return head + "基準は、下の「優良銘柄の基準」に書いてあります。";
  const inc = c.min_increase_years > 0 ? `・連続増配${c.min_increase_years}年以上` : "(連続増配は問いません)";
  return head + `非減配${c.min_nocut_years}年以上${inc}・利回り${c.min_yield}%以上・配当性向${c.max_payout}%以下・ROE${c.min_roe}%以上・時価総額${c.min_market_cap_oku}億円以上・1日の売買代金${c.min_turnover_man}万円以上(取れない項目は除きません)。\n` +
    "かつ、警告(直近の決算期の赤字・直近3年以内の減配など)がないこと。詳しくは、下の「優良銘柄の基準」へ。";
}

/** 「長期保有向きのみ」: 実績(非減配・連続増配の年数)と、会社の大きさだけで決める印。利回りは問わない */
export const tipLongTerm = (): string =>
  `長期保有向きの印が付いた銘柄だけ。非減配${LONGTERM.minNocut}年以上・連続増配${LONGTERM.minIncrease}年以上・時価総額${LONGTERM.minCapOku}億円以上、の3つを満たすもの。\n利回りの高さ・ROE・配当性向は問いません(それらを見る「優良」とは別の印です)。長く増やしてきた王道を探すのに使えます。`;

/** 「減配リスク低のみ」 */
export const TIP_LOW_RISK = "減配リスクが「低」の銘柄だけ。配当性向・赤字・営業CFの配当カバー・会社予想の配当・直近の四半期・自己資本比率などを、決まったルールで足し引きした目安です(買い時の点数とは別)。判定に使える観点が少ない銘柄は、「判定不可」として、出ません。詳しくは、詳細の「減配リスク」へ。";

/** 「減配リスク高を除く」 */
export const TIP_NO_HIGH_RISK = "減配リスクが「高」の銘柄を除きます(中・低・判定不可は残ります)。「低のみ」より、ゆるい絞り込みです。減配リスクは、配当性向・赤字・営業CFの配当カバー・会社予想の配当・直近の四半期・自己資本比率などを、決まったルールで足し引きした目安で、減配を予測するものではありません。";

export const TIP_FAV = "★(お気に入り)を付けた銘柄だけ。一覧の左端の★を押すと、付け外しできます(このブラウザに保存されます)。";

export const tipHeld = (heldCount: number): string => heldCount > 0
  ? "ポートフォリオのタブで読み込んだ、保有している日本株(Jリートを含む)だけを出します。"
  : "ポートフォリオのタブで、SBI証券・楽天証券の保有証券のCSVを読み込むと、使えます。";

export const TIP_CAUSE = "利回りが高く見える理由で絞ります。\n増配: 直近の決算期に、配当が10%以上増えた。\n株価の下落: 1年で25%以上、または3年の高値から30%以上、下がった(業績悪化などの可能性があるので、原因の確認が必要です)。";
