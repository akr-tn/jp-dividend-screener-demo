import { DISCLAIMER } from "../../lib/wording";
import type { Metrics, Reason, Signal } from "../../types";
import { yen } from "../../lib/format";

/** 総合スコアの内訳: 3つの点数 → 警告 → 観点別バー → 各ルールの根拠。
 *  根拠(reasons)は、詳細のファイルにあり、読み込み中は undefined(バーだけ先に出して、根拠は、読み込めてから出す) */
export default function SignalCard({ signal: g, reasons, metrics }: { signal: Signal; reasons?: Reason[]; metrics?: Metrics }) {
  const rsAll = reasons ?? g.reasons;   // 古いデータ(一覧の中に入っている)も、そのまま読める
  const capped = g.score < g.raw_score;
  const small = g.size_limit?.limited === true;
  // 8つの観点を、3つの点数ごとにまとめて見せる。古いデータ(観点の対応がない)は、これまでどおり一列に並べる
  const grouped = !!g.groups && g.groups.every((x) => Array.isArray(x.categories));
  // 観点ごとに、バーのすぐ下に、その観点を作っている指標(値・得点・満点)と、取得できず外れた指標を、最初から出す
  const catRow = (c: Signal["categories"][number]) => {
    const rs = (rsAll ?? []).filter((r) => r.category === c.key);
    return (
      <div key={c.key} className="cat-d">
        <div className="cat">
          <span className="cat-l" title={c.label}>{c.label.split("(")[0]}</span>
          <span className="bar"><i style={{ width: `${c.max ? (c.score / c.max) * 100 : 0}%` }} /></span>
          <span className="cat-v">{c.score}/{c.max}</span>
        </div>
        <div className="cat-note">{c.label.includes("(") ? `見る指標: ${c.label.slice(c.label.indexOf("(") + 1, -1)}` : null}</div>
        <ul className="reasons cat-reasons">
          {rs.map((r, i) => (
            <li key={i} className={r.ok ? "" : "ng"}>
              {r.text}{r.pts != null && r.max != null ? <span className="pts">{r.pts}/{r.max}点</span> : null}
            </li>
          ))}
          {(c.missing ?? []).length > 0 && <li className="miss">取得できず、採点から外した指標: {c.missing!.join("・")}</li>}
        </ul>
      </div>
    );
  };
  return (
    <div className="card">
      <h3>判定点の根拠</h3>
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
      {g.growth_parts && g.growth_parts.length > 0 && (
        <div className="sub growth-parts" title="成長性の内訳。表示だけで、点・判定には影響しません。「増配の見込み」の点の帯ごとに、その後の増配の割合を、毎日の記録(通知タブの「ライブ検証」)で測っています">
          成長性の内訳:{" "}
          {g.growth_parts.map((x, i) => (
            <span key={x.key}>{i > 0 && " / "}{x.label} <b>{x.score ?? "-"}</b>{x.available < 0.5 && x.score != null ? "(参考値)" : ""}</span>
          ))}
        </div>
      )}
      {g.reliability && <ReliabilityBlock r={g.reliability} m={metrics} />}
      {g.balance_gate && !g.balance_gate.passed && (
        <ul className="warnings gate">
          <li>
            {g.balance_gate.failed.join("・")}が基準(安定性{g.balance_gate.need.stability}点・成長性{g.balance_gate.need.growth}点)に届かないため、「候補」とは判定しません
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
              ? "過去との比較ができる指標がないため、「候補」とは判定しません"
              : `過去と比べて割安と言える指標が足りないため、「候補」とは判定しません(割安 ${g.gate.favorable.length}/${g.gate.available.length}、必要 ${g.gate.need})`}
          </li>
          {capped && g.warnings.length === 0 && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {small && g.size_limit && (
        <ul className="warnings gate">
          <li>時価総額が{yen(g.size_limit.min)}未満({yen(g.size_limit.market_cap)})のため、「候補」とは判定しません</li>
          {capped && g.warnings.length === 0 && g.gate.passed && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {g.cut_risk_gate?.limited && (
        <ul className="warnings gate">
          <li>減配リスクが「高」のため、「候補」とは判定しません(理由は、下の「減配リスク」)</li>
          {capped && g.warnings.length === 0 && g.gate.passed && !small && (g.balance_gate?.passed ?? true) && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
        </ul>
      )}
      {g.drop_gate?.limited && (
        <ul className="warnings gate">
          <li>株価の急落に、業績や配当の悪化(赤字・四半期の純利益が前年比20%以上の減少・直近の減配)が重なっているため、「候補」とは判定しません。次の決算で、利益と配当の予想を確かめてください</li>
          {capped && g.warnings.length === 0 && g.gate.passed && !small && (g.balance_gate?.passed ?? true) && !g.cut_risk_gate?.limited && <li className="cap">スコアの上限を{g.score}点に制限しています(素点 {g.raw_score}点)</li>}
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
          {(rsAll ?? []).map((r, i) => <li key={i} className={r.ok ? "" : "ng"}>{r.text}</li>)}
        </ul>
      )}
      {!rsAll && <div className="sub" role="status">各指標の値と点数を、読み込み中…</div>}
      <div className="sub" style={{ marginTop: 6 }}>スコア70以上=候補(うち優良は厳選)。素点は70以上でも、上の条件で止まったもの=条件待ち(点は69が上限)/ 65以上=注目 / 50以上=様子見 / 未満=見送り(目安)。総合スコアは、割安度40(利回り15・株価の割安度16・タイミング9)・安定性30(配当の安定性18・財務8・株価の安定性・流動性4)・成長性30(成長〈配当・利益〉12・収益性18)の配点の合計です。収益性は、ROE・営業利益率・EPSの成長・売上成長を見ます。割安度は、利回りの水準と、その銘柄自身の過去(利回り・PER・PBR・株価位置)との比較を軸にしています。「候補」には、過去比較の指標のうち2つ以上が割安を示すこと、安定性が50点以上・成長性が40点以上であること(使える指標が少ない場合は判定しません)、時価総額が500億円以上であること(取れない場合は除きません)が必要です。自己資本比率は、金融業では対象外です。PER・PBRの過去は、取得できる直近4〜5期の概算です。金融業などは一部の指標が取得できず、その分は採点から外れます。</div>
      <div className="sub" style={{ marginTop: 6 }}>{DISCLAIMER}</div>
    </div>
  );
}

/** データ信頼度: 取得率・基準日・取れなかった指標と、その会社には当てはまらない(対象外の)指標を、分けて見せる。
 *  重要な指標が足りないと、「候補」とは判定しない(足りないことを、良い・悪いに数えない) */
function ReliabilityBlock({ r, m }: { r: NonNullable<Signal["reliability"]>; m?: Metrics }) {
  const dates: [string, string | null | undefined][] = [
    ["株価", m?.price_date], ["決算(年次)", m?.financial_end], ["四半期", m?.quarter_end], ["最後の権利落ち", m?.dividend_last],
  ];
  return (
    <div className={`rel rel-${r.level === "高" ? "hi" : r.level === "中" ? "mid" : "lo"}`}>
      <div className="rel-h">
        <b>データ信頼度: {r.level}</b>
        <span className="sub">判定に使える指標の取得率 {Math.round(r.rate * 100)}%</span>
      </div>
      <div className="sub rel-dates">
        基準日: {dates.map(([k, v]) => `${k} ${v ?? "不明"}`).join(" / ")}
      </div>
      {!r.passed && (
        <ul className="warnings gate">
          <li>
            {r.key_missing.length > 0
              ? `重要な指標(${r.key_missing.join("・")})が取得できていないため、「候補」とは判定しません`
              : "取得できた指標が少ないため、「候補」とは判定しません"}
          </li>
        </ul>
      )}
      {r.missing.length > 0 && <div className="sub">取得できなかった指標: {r.missing.join("・")}</div>}
      {r.na.length > 0 && (
        <div className="sub">
          対象外(この会社には当てはまらない指標。減点も、取得率の計算にも入れません): {r.na.map((x) => `${x.name}(${x.reason})`).join("、")}
        </div>
      )}
    </div>
  );
}
