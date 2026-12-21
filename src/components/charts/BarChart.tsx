import { pickLabels } from "../../lib/barLabels";
import type { AnnualDividend } from "../../types";
import { H, PAD as P, W } from "./layout";

const SIDE = 8;          // 左右の余白。縦軸の目盛りが無いので、折れ線グラフの左余白(P.l)は使わず、左右をそろえる
const CHAR = 6.8;        // 文字1つの幅(12pxの数字)。ラベルの幅の見積もりに使う

/** 年間配当。前年より減った年は赤で表示する。digits は、金額の小数の桁数。
 * 棒が多いと、ラベルが重なるので、重ならない分だけ出す(年は、新しい側から1つおきなど。金額は、最新・最大・減配の年を先に残す) */
export default function BarChart({ rows, digits = 1 }: { rows: AnnualDividend[]; digits?: number }) {
  if (!rows.length) return <span className="sub">データなし</span>;
  const top = 14, hi = Math.max(...rows.map((r) => r.dividend)) * 1.1;
  const bw = (W - SIDE * 2) / rows.length;
  const centers = rows.map((_, i) => SIDE + i * bw + bw / 2);
  const texts = rows.map((r) => r.dividend.toFixed(digits));
  const maxLen = Math.max(...texts.map((t) => t.length));
  const last = rows.length - 1, peak = rows.reduce((b, r, i) => (r.dividend > rows[b].dividend ? i : b), 0);
  const drops = rows.map((_, i) => i).filter((i) => i > 0 && rows[i].dividend < rows[i - 1].dividend).reverse();   // 減配の年(新しい順)
  const yearShown = pickLabels(centers, 4 * CHAR + 4, [last]);
  const valueShown = pickLabels(centers, maxLen * CHAR + 3, [last, peak, ...drops]);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img">
      {rows.map((r, i) => {
        const h = (r.dividend / hi) * (H - top - P.b), x = SIDE + i * bw;
        const prev = rows[i - 1]?.dividend;
        const fill = prev == null || r.dividend >= prev ? "var(--acc)" : "var(--bad)";
        return (
          <g key={r.year}>
            <rect x={x + 3} y={H - P.b - h} width={Math.max(bw - 6, 1)} height={h} fill={fill} rx={2} />
            {valueShown.has(i) && <text x={x + bw / 2} y={H - P.b - h - 3} textAnchor="middle">{texts[i]}</text>}
            {yearShown.has(i) && <text x={x + bw / 2} y={H - 5} textAnchor="middle">{r.year}</text>}
          </g>
        );
      })}
      <line x1={SIDE} x2={W - SIDE} y1={H - P.b} y2={H - P.b} stroke="var(--line)" />
    </svg>
  );
}
