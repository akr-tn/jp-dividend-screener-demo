import type { Signal } from "../../types";

/** 買い時スコアの内訳: 警告 → 観点別バー → 各ルールの根拠 */
export default function SignalCard({ signal: g }: { signal: Signal }) {
  const capped = g.score < g.raw_score;
  return (
    <div className="card">
      <h3>買い時の根拠</h3>
      {g.warnings.length > 0 && (
        <ul className="warnings">
          {g.warnings.map((w) => <li key={w}>{w}</li>)}
          {capped && <li className="cap">警告があるため、スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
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
      <div className="sub" style={{ marginTop: 6 }}>スコア70以上=買い時 / 50以上=検討 / 未満=様子見(目安)。PER・PBRは業種を問わず一律の基準です。</div>
    </div>
  );
}
