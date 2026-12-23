import type { Earnings, EarningsFigure } from "../../types";

const ROWS = [["sales", "売上高(収益)"], ["op", "営業利益"], ["ord", "経常利益・税引前"], ["net", "純利益"]] as const;
const QUARTER = { 1: "第1四半期(累計)", 2: "第2四半期・中間(累計)", 3: "第3四半期(累計)", 4: "通期" } as const;

const oku = (v: number) => `${(v / 1e8).toLocaleString("ja-JP", { maximumFractionDigits: Math.abs(v) < 1e10 ? 1 : 0 })}億円`;

function Cell({ f }: { f?: EarningsFigure }) {
  if (!f) return <td>-</td>;
  return <td>{oku(f.v)}<span className="yoy">{f.turn ?? (f.v < 0 ? "赤字" : f.yoy == null ? "-" : `${f.yoy > 0 ? "+" : ""}${f.yoy.toFixed(1)}%`)}</span></td>;
}

/** 直近の決算(決算短信の数字を、機械的にまとめたもの)。評価は参考で、点数・判定には入れない */
export default function EarningsCard({ e }: { e?: Earnings | null }) {
  if (!e) {
    return (
      <div className="card">
        <h3>直近の決算</h3>
        <p className="sub">まだ取り込めていません。決算短信は公開から約40日で取れなくなるため、次の決算発表から表示されます。</p>
      </div>
    );
  }
  const plan = e.plan;
  return (
    <div className="card">
      <h3>直近の決算 {e.verdict && <span className={`badge ev-${e.verdict}`}>{e.verdict}</span>}</h3>
      <p className="sub">{e.fy}年{e.fm}月期 {QUARTER[e.q]}・{e.t.replaceAll("-", "/")}発表</p>
      <ul className="er-points">
        {e.points.map((p) => <li key={p.text} className={p.ok === true ? "ok" : p.ok === false ? "ng" : ""}>{p.text}</li>)}
      </ul>
      <table className="er-table">
        <thead><tr><th></th><th>実績<span className="yoy">前年比</span></th>{plan && <th>{plan.fy}年{e.fm}月期の予想<span className="yoy">前年比</span></th>}</tr></thead>
        <tbody>
          {ROWS.filter(([k]) => e.result[k] || plan?.[k]).map(([k, label]) => (
            <tr key={k}><td>{label}</td><Cell f={e.result[k]} />{plan && <Cell f={plan[k]} />}</tr>
          ))}
        </tbody>
      </table>
      <p className="sub">決算短信の数字を機械的にまとめた参考情報です。総合スコア・買い時の判定には入れていません。詳しくは、会社の決算資料を確認してください。</p>
    </div>
  );
}
