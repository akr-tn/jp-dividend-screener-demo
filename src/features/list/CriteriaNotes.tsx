import type { QualityCriteria, Stock } from "../../types";
import { BUY_NOTE, FINAL_NOTE, checkLabels } from "../../lib/criteriaNotes";

/** 一覧の上の、基準の説明(閉じた状態)。「優良銘柄の基準」「買時判定の基準」「総合点(参考)」「定番条件チェック」。 */
export default function CriteriaNotes({ criteria, stocks }: { criteria: QualityCriteria; stocks: Stock[] }) {
  const labels = checkLabels(stocks);
  return (
    <div className="q-notes">
      <details className="q-note">
        <summary>優良銘柄の基準</summary>
        <p className="sub tab-note">
          優良: 非減配{criteria.min_nocut_years}年以上{criteria.min_increase_years > 0 ? `・連続増配${criteria.min_increase_years}年以上` : "(配当が同額の年は、減配に数えません。連続増配は問いません)"}(決算期ごとに数えます)で、利回り{criteria.min_yield}%以上・配当性向{criteria.max_payout}%以下・ROE{criteria.min_roe}%以上・時価総額{criteria.min_market_cap_oku}億円以上・1日の売買代金{criteria.min_turnover_man}万円以上(取れない場合は除きません)、
          かつ総合スコアの警告(直近の決算期の純利益がマイナス〈赤字〉、直近3年以内の減配など)がない銘柄です。
          機械的な目安で、将来の増配を保証するものではありません。
        </p>
      </details>
      <details className="q-note">
        <summary>買時判定の基準</summary>
        <div className="sub tab-note">
          <p>「長く持てる配当株が、いま買い時か」を見る判定です。割安度・安定性・成長性の3つの点数を合わせた<b>判定点(0〜100)</b>で決めます(下の定番条件チェックは使いません)。</p>
          <ul>
            {BUY_NOTE.tiers.map(([name, range]) => <li key={name}><b>{name}</b>: {range}</li>)}
            <li><b>厳選</b>: 候補のうち、優良銘柄でもあるもの</li>
          </ul>
          <p>点が高くても、次のどれかに当てはまると、「候補」にならず、「条件待ち」になります(点は{BUY_NOTE.cap}点が上限で、元の点は「元85」のように出ます。止まっている条件は、条件待ちのバッジの吹き出しに出ます)。</p>
          <ul>
            <li>安定性が{BUY_NOTE.stabilityMin}点未満、または成長性が{BUY_NOTE.growthMin}点未満</li>
            <li>過去比較の4つの物差し(利回り・PER・PBR・株価位置)のうち、割安を示すものが2つ未満</li>
            <li>時価総額が{BUY_NOTE.marketCapOku}億円未満</li>
            <li>判定に使える指標が足りない</li>
            <li>警告がある(赤字・直近3年以内の減配・配当性向100%超など)</li>
            <li>減配リスクが「高」</li>
            <li>株価の急落に、業績や配当の悪化が重なっている(名前の横の「急落⚠」)</li>
          </ul>
          <p>「あと▲◯%」は、目安株価(過去10年の利回りの上位20%ライン)まで下がる必要がある幅です。65点と50点の区切りは経験則で、検証できていません。</p>
        </div>
      </details>
      <details className="q-note">
        <summary>総合点(参考)</summary>
        <p className="sub tab-note">
          総合点(参考) = 判定点 × {FINAL_NOTE.weightScore}% + 定番条件チェックの達成率 × {FINAL_NOTE.weightCheck}%(0〜100)。達成率は、判定できた項目のうち、○の割合です(判定できる項目がなければ「-」)。
          <b>表示用で、買時判定(候補・注目など)には使いません</b>。{FINAL_NOTE.weightScore}:{FINAL_NOTE.weightCheck}は、根拠のある数字ではなく、仮の初期値です。毎日の記録(ライブ検証)と、その後の値動き・増配を比べて、見直します。
        </p>
      </details>
      <details className="q-note">
        <summary>定番条件チェック</summary>
        <div className="sub tab-note">
          <p>高配当株の定番条件を、10項目で見る表です。○(満たす)・×(満たさない)・-(判定できない)で出し、一覧には、○の数を出します(判定できない項目は、数えません)。買時判定の採点には使いません。</p>
          {labels.length > 0 && <ol>{labels.map((l, i) => <li key={i}>{l}</li>)}</ol>}
          <p>取れる決算は直近4〜5期なので、「上昇トレンド」は、その範囲での傾向です。項目ごとの値と基準は、詳細画面で見られます。</p>
        </div>
      </details>
    </div>
  );
}
