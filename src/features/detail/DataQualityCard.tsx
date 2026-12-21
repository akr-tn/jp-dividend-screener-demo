import type { DataQualityItem, Stock } from "../../types";

const TONE: Record<string, string> = { 良好: "c-increase", 注意: "c-check", 不足: "c-drop" };

/** データの質: この銘柄の数字を、どれくらい信用できるか。取れていない項目・配当の履歴の短さ・特別配当らしい年・Yahooの値とのずれ・古さ。
 *  判定(買い時の点数・減配リスク)には使わない、数字を読むときの注意書き。項目の文は、詳細のファイルにあり、読み込み中は undefined */
export default function DataQualityCard({ stock: s, items }: { stock: Stock; items?: DataQualityItem[] }) {
  const q = s.data_quality;
  if (!q) return null;
  const warn = (items ?? []).filter((i) => i.sev === "warn"), info = (items ?? []).filter((i) => i.sev === "info");
  return (
    <div className="card">
      <h3>データの質 <span className={`c-badge ${TONE[q.level]}`}>{q.level}</span>
        <span className="sub"> {q.level === "良好" ? "気になる点は、見つかっていません" : q.level === "注意" ? `注意が${q.warns}件あります` : "取れていない項目が多く、判定の根拠が少なめです"}</span></h3>
      {items === undefined ? <p className="sub">内容を読み込み中…</p> : items.length === 0 ? (
        <p className="sub">取れていない項目・ずれ・古さは、見つかっていません。</p>
      ) : (
        <ul className="reasons">
          {warn.map((i) => <li key={i.id + i.text} className="ng">{i.text}</li>)}
          {info.map((i) => <li key={i.id + i.text} className="miss">{i.text}</li>)}
        </ul>
      )}
      <p className="sub">取れていない項目・配当の履歴の短さ・特別配当らしい年・Yahooの値とのずれ・古さを、決まったルールで見つけたものです。買い時の判定・減配リスクの点には使っていません(数字を読むときの注意書き)。</p>
    </div>
  );
}
