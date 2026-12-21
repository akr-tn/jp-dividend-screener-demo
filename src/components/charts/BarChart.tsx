import { pickLabels } from "../../lib/barLabels";
import type { AnnualDividend } from "../../types";
import { H, PAD as P, W } from "./layout";

const SIDE = 2;          // 左右の余白。縦軸の目盛りが無いので、折れ線グラフの左余白(P.l=40)は使わず、棒を、カードのタイトルの端までそろえる
const CHAR = 6.8;        // 文字1つの幅(12pxの数字)。ラベルの幅の見積もりに使う

/** 年間配当。前年より減った年は赤で表示する。digits は、金額の小数の桁数。
 * 棒が多くて、4桁の年(2026)が入らないときは、下2桁(26)にする。それでも入らないときだけ、新しい側から間引く。金額は、全部出す */
export default function BarChart({ rows, digits = 1 }: { rows: AnnualDividend[]; digits?: number }) {
  if (!rows.length) return <span className="sub">データなし</span>;
  const top = 14, hi = Math.max(...rows.map((r) => r.dividend)) * 1.1;
  const bw = (W - SIDE * 2) / rows.length;
  const centers = rows.map((_, i) => SIDE + i * bw + bw / 2);
  const full = pickLabels(centers, 4 * CHAR + 4);
  const short = full.size < rows.length;                                   // 4桁が全部は入らない → 下2桁
  const yearShown = short ? pickLabels(centers, 2 * CHAR + 4) : full;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img">
      {rows.map((r, i) => {
        const h = (r.dividend / hi) * (H - top - P.b), x = SIDE + i * bw;
        const prev = rows[i - 1]?.dividend;
        const fill = prev == null || r.dividend >= prev ? "var(--acc)" : "var(--bad)";
        return (
          <g key={r.year}>
            <rect x={x + 3} y={H - P.b - h} width={Math.max(bw - 6, 1)} height={h} fill={fill} rx={2} />
            <text x={x + bw / 2} y={H - P.b - h - 3} textAnchor="middle">{r.dividend.toFixed(digits)}</text>
            {yearShown.has(i) && <text x={x + bw / 2} y={H - 5} textAnchor="middle">{short ? String(r.year).slice(-2) : r.year}</text>}
          </g>
        );
      })}
      <line x1={SIDE} x2={W - SIDE} y1={H - P.b} y2={H - P.b} stroke="var(--line)" />
    </svg>
  );
}
