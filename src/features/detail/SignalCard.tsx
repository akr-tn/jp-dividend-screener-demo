import { DISCLAIMER } from "../../lib/wording";
import type { Signal } from "../../types";
import { yen } from "../../lib/format";

/** 総合スコアの内訳: 3つの点数 → 警告 → 観点別バー → 各ルールの根拠 */
export default function SignalCard({ signal: g }: { signal: Signal }) {
  const capped = g.score < g.raw_score;
  const small = g.size_limit?.limited === true;
  // 6つの観点を、3つの点数ごとにまとめて見せる。古いデータ(観点の対応がない)は、これまでどおり一列に並べる
  const grouped = !!g.groups && g.groups.every((x) => Array.isArray(x.categories));
  // 観点ごとに、開くと、その観点を作っている指標(値・得点・満点)と、取得できず外れた指標が見える
  const catRow = (c: Signal["categories"][number]) => {
    const rs = g.reasons.filter((r) => r.category === c.key);
    return (
      <details key={c.key} className="cat-d">
        <summary className="cat">
          <span className="cat-l" title={c.label}>{c.label.split("(")[0]}</span>
          <span className="bar"><i style={{ width: `${c.max ? (c.score / c.max) * 100 : 0}%` }} /></span>
          <span className="cat-v">{c.score}/{c.max}</span>
        </summary>
        <div className="cat-note">{c.label.includes("(") ? `見る指標: ${c.label.slice(c.label.indexOf("(") + 1, -1)}` : null}</div>
        <ul className="reasons cat-reasons">
          {rs.map((r, i) => (
            <li key={i} className={r.ok ? "" : "ng"}>
              {r.text}{r.pts != null && r.max != null ? <span className="pts">{r.pts}/{r.max}点</span> : null}
            </li>
          ))}
          {(c.missing ?? []).length > 0 && <li className="miss">取得できず、採点から外した指標: {c.missing!.join("・")}</li>}
        </ul>
      </details>
    );
  };
  return (
    <div className="card">
      <h3>総合スコアの根拠</h3>
      {g.groups && (
        <div className="groups">
          {g.groups.map((x) => (
            <div key={x.key} className="group" title={x.score == null ? "使える指標がありません" : x.available < 0.4 ? "使える指標が少ないため、参考値です" : undefined}>
              <div className="group-l">{x.label}</div>
              <div className={`group-v${x.score == null ? "" : x.score >= 70 ? " sc-hi" : x.score < 50 ? " sc-lo" : ""}`}>{x.score ?? "-"}</div>
              <div className="sub">{x.available < 0.4 && x.score != null ? "参考値" : "/ 100"}</div>
            </div>
          ))}
        </div>
      )}
      {g.balance_gate && !g.balance_gate.passed && (
        <ul className="warnings gate">
          <li>
            {g.balance_gate.failed.join("・")}が基準(安定性{g.balance_gate.need.stability}点・成長性{g.balance_gate.need.growth}点)に届かないため、「有望」とは判定しません
          </li>
          {capped && g.warnings.length === 0 && g.gate.passed && !small && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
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
              ? "過去との比較ができる指標がないため、「有望」とは判定しません"
              : `過去と比べて割安と言える指標が足りないため、「有望」とは判定しません(割安 ${g.gate.favorable.length}/${g.gate.available.length}、必要 ${g.gate.need})`}
          </li>
          {capped && g.warnings.length === 0 && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {small && g.size_limit && (
        <ul className="warnings gate">
          <li>時価総額が{yen(g.size_limit.min)}未満({yen(g.size_limit.market_cap)})のため、「有望」とは判定しません</li>
          {capped && g.warnings.length === 0 && g.gate.passed && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {g.gate.passed && g.gate.available.length > 0 && (
        <div className="sub" style={{ marginBottom: 6 }}>過去比較で割安と言える指標: {g.gate.favorable.join("・")}({g.gate.favorable.length}/{g.gate.available.length})</div>
      )}
      {grouped ? (
        g.groups!.map((x) => {
          const cats = g.categories.filter((c) => x.categories!.includes(c.key));
          return cats.length === 0 ? null : (
            <div key={x.key} className="cats-block">
              <div className="cats-h">{x.label}</div>
              <div className="cats">{cats.map(catRow)}</div>
            </div>
          );
        })
      ) : (
        <div className="cats">{g.categories.map(catRow)}</div>
      )}
      {!grouped && (
        <ul className="reasons">
          {g.reasons.map((r, i) => <li key={i} className={r.ok ? "" : "ng"}>{r.text}</li>)}
        </ul>
      )}
      {grouped && <div className="sub" style={{ margin: "4px 0" }}>観点の行を押すと、その観点を作っている指標(値・得点)が見られます。</div>}
      <div className="sub" style={{ marginTop: 6 }}>スコア70以上=有望 / 50以上=検討 / 未満=様子見(目安)。総合スコアは、割安度40(利回り20・株価の割安度20)・安定性30(配当の安定性18・財務・流動性12)・成長性30(成長〈配当・利益〉12・収益性18)の配点の合計です。収益性は、ROE・営業利益率・EPSの成長・売上成長を見ます。割安度は、利回りの水準と、その銘柄自身の過去(利回り・PER・PBR・株価位置)との比較を軸にしています。「有望」には、過去比較の指標のうち2つ以上が割安を示すこと、安定性が50点以上・成長性が40点以上であること(使える指標が少ない場合は判定しません)、時価総額が300億円以上であること(取れない場合は除きません)が必要です。自己資本比率は、金融業では対象外です。PER・PBRの過去は、取得できる直近4〜5期の概算です。金融業などは一部の指標が取得できず、その分は採点から外れます。</div>
      <div className="sub" style={{ marginTop: 6 }}>{DISCLAIMER}</div>
    </div>
  );
}
