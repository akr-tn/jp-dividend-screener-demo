import { DISCLAIMER } from "../../lib/wording";
import type { Signal } from "../../types";
import { yen } from "../../lib/format";

/** 買い時スコアの内訳: 警告 → 観点別バー → 各ルールの根拠 */
export default function SignalCard({ signal: g }: { signal: Signal }) {
  const capped = g.score < g.raw_score;
  const small = g.size_limit?.limited === true;
  return (
    <div className="card">
      <h3>割安度の根拠</h3>
      {g.warnings.length > 0 && (
        <ul className="warnings">
          {g.warnings.map((w) => <li key={w}>{w}</li>)}
          {capped && <li className="cap">警告があるため、スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {!g.gate.passed && (
        <ul className="warnings gate">
          <li>
            {g.gate.available.length === 0
              ? "過去との比較ができる指標がないため、「割安」とは判定しません"
              : `過去と比べて割安と言える指標が足りないため、「割安」とは判定しません(割安 ${g.gate.favorable.length}/${g.gate.available.length}、必要 ${g.gate.need})`}
          </li>
          {capped && g.warnings.length === 0 && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {small && g.size_limit && (
        <ul className="warnings gate">
          <li>時価総額が{yen(g.size_limit.min)}未満({yen(g.size_limit.market_cap)})のため、「割安」とは判定しません</li>
          {capped && g.warnings.length === 0 && g.gate.passed && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {g.gate.passed && g.gate.available.length > 0 && (
        <div className="sub" style={{ marginBottom: 6 }}>過去比較で割安と言える指標: {g.gate.favorable.join("・")}({g.gate.favorable.length}/{g.gate.available.length})</div>
      )}
      <div className="cats">
        {g.categories.map((c) => (
          <div key={c.key} className="cat">
            <span className="cat-l">{c.label}</span>
            <span className="bar"><i style={{ width: `${(c.score / c.max) * 100}%` }} /></span>
            <span className="cat-v">{c.score}/{c.max}</span>
          </div>
        ))}
      </div>
      <ul className="reasons">
        {g.reasons.map((r, i) => <li key={i} className={r.ok ? "" : "ng"}>{r.text}</li>)}
      </ul>
      <div className="sub" style={{ marginTop: 6 }}>スコア70以上=割安 / 50以上=検討 / 未満=様子見(目安)。割安度は、その銘柄自身の過去(利回り・PER・PBR・株価位置)との比較を軸に、一律基準と同業比も補助的に見ています。「買い時」には、過去比較の指標のうち2つ以上が割安を示すことと、時価総額が300億円以上であること(取れない場合は除きません)が必要です。PER・PBRの過去は、取得できる直近4〜5期の概算です。金融業などは一部の指標が取得できず、その分は採点から外れます。</div>
      <div className="sub" style={{ marginTop: 6 }}>{DISCLAIMER}</div>
    </div>
  );
}
