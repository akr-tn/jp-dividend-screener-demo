import type { AnnualDividend } from "../../types";
import { H, PAD as P, W } from "./layout";

/** 年間配当。前年より減った年は赤で表示する。 */
export default function BarChart({ rows }: { rows: AnnualDividend[] }) {
  if (!rows.length) return <span className="sub">データなし</span>;
  const top = 14, hi = Math.max(...rows.map((r) => r.dividend)) * 1.1;
  const bw = (W - P.l - P.r) / rows.length;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img">
      {rows.map((r, i) => {
        const h = (r.dividend / hi) * (H - top - P.b), x = P.l + i * bw;
        const prev = rows[i - 1]?.dividend;
        const fill = prev == null || r.dividend >= prev ? "var(--acc)" : "var(--bad)";
        return (
          <g key={r.year}>
            <rect x={x + 3} y={H - P.b - h} width={bw - 6} height={h} fill={fill} rx={2} />
            <text x={x + bw / 2} y={H - P.b - h - 3} textAnchor="middle">{r.dividend.toFixed(1)}</text>
            <text x={x + bw / 2} y={H - 5} textAnchor="middle">{r.year}</text>
          </g>
        );
      })}
      <line x1={P.l} x2={W - P.r} y1={H - P.b} y2={H - P.b} stroke="var(--line)" />
    </svg>
  );
}
