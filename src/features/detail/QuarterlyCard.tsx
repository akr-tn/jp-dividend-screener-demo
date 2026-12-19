import type { Quarter, QuarterChange, QuarterYoy } from "../../types";
import { yen, ymd } from "../../lib/format";

const ROWS: { key: "revenue" | "op_income" | "net_income"; label: string }[] = [
  { key: "revenue", label: "売上高" },
  { key: "op_income", label: "営業利益" },
  { key: "net_income", label: "純利益" },
];

/** 前年同期比の表示。両方プラスなら増減率、基準がゼロ以下なら区分(率が極端になるため) */
export function changeText(c: QuarterChange | null | undefined): string {
  if (!c) return "-";
  if (c.kind !== "pct" || c.pct == null) return c.kind;
  return `${c.pct > 0 ? "+" : ""}${c.pct.toFixed(1)}%`;
}

function tone(c: QuarterChange | null | undefined): string {
  if (!c) return "";
  if (c.kind === "赤字転落" || c.kind === "赤字継続") return "bad";
  if (c.kind === "黒字転換" || (c.pct != null && c.pct > 0)) return "good";
  return c.pct != null && c.pct < 0 ? "bad" : "";
}

export default function QuarterlyCard({ quarters, yoy }: { quarters: Quarter[]; yoy: QuarterYoy | null | undefined }) {
  if (!quarters.length) return <span className="sub">取得できませんでした</span>;
  return (
    <div>
      <table className="fin">
        <thead>
          <tr>
            <th>四半期末</th>
            {ROWS.map((r) => <th key={r.key} className="n">{r.label}</th>)}
          </tr>
        </thead>
        <tbody>
          {quarters.map((q) => (
            <tr key={q.period_end}>
              <td>{q.period_end.slice(0, 7).replace("-", "/")}</td>
              {ROWS.map((r) => <td key={r.key} className="n">{yen(q[r.key])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {yoy ? (
        <div className="q-yoy">
          <div className="sub">最新(~{ymd(yoy.period_end)})の、前年同期(~{ymd(yoy.prev_end)})比</div>
          <div className="q-yoy-row">
            {ROWS.map((r) => (
              <span key={r.key} className={`q-chip ${tone(yoy.items[r.key])}`}>{r.label} {changeText(yoy.items[r.key])}</span>
            ))}
          </div>
          {yoy.stale && <div className="sub">注意: 最新の四半期が、株価の日付より約5か月以上前です(決算の反映が遅れている可能性)。</div>}
        </div>
      ) : (
        <div className="sub">前年同期と比べられる四半期がありません(営業利益のない銀行などは、売上・純利益のみ)。</div>
      )}
      <div className="sub">1四半期(3か月)の値です。参考の表示だけで、買い時の判定には使いません。減配は、減益のあとに来ることが多いので、営業利益・純利益の大幅な減益が続くときは、配当の持続性を確かめてください。</div>
    </div>
  );
}
