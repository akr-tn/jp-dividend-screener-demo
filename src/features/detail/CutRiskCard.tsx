import type { CutRiskFactor, Stock } from "../../types";

const TONE: Record<string, string> = { 低: "c-increase", 中: "c-check", 高: "c-drop" };

/** 減配リスク: 配当を減らす可能性の目安(低・中・高)と、その理由。買い時の点数とは別の軸で、決まったルールで足し引きしたもの。
 *  理由の文は、詳細のファイルにあり、読み込み中は undefined(レベルだけ先に出す) */
export default function CutRiskCard({ stock: s, factors }: { stock: Stock; factors?: CutRiskFactor[] }) {
  const r = s.cut_risk;
  if (!r) return null;
  const up = (factors ?? []).filter((f) => f.pts > 0), down = (factors ?? []).filter((f) => f.pts < 0);
  return (
    <div className="card">
      <h3>減配リスク <span className={`c-badge ${r.level ? TONE[r.level] : ""}`}>{r.level ?? "判定不可"}</span>
        <span className="sub"> {r.level ? `危険の点 ${r.pts}(1以下=低・2〜3=中・4以上=高)` : `判定に使えた観点が${r.checks}つで、少なすぎます`}</span></h3>
      {factors === undefined ? <p className="sub">理由を読み込み中…</p> : factors.length === 0 ? (
        <p className="sub">当てはまった危険の材料は、ありません。</p>
      ) : (
        <ul className="reasons">
          {up.map((f) => <li key={f.id} className="ng">{f.text}<span className="pts">+{f.pts}</span></li>)}
          {down.map((f) => <li key={f.id}>{f.text}<span className="pts">{f.pts}</span></li>)}
        </ul>
      )}
      <p className="sub">配当性向・赤字・直近3年以内の減配・営業CFの配当カバー・会社予想の配当・直近の四半期・自己資本比率・利回りの高さを足し、無借金・累進配当・連続増配を引いた目安です。「減配が決まった」という意味ではなく、予測でもありません。当たっているかは、毎日の記録(ライブ検証)で、実際の減配と突き合わせて測っています。</p>
    </div>
  );
}
