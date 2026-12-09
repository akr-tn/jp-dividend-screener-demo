import type { Point } from "../../types";
import { H, PAD as P, W } from "./layout";

interface Props {
  points: Point[];
  /** 平均線(任意) */
  avg?: number | null;
  unit?: string;
}

export default function LineChart({ points, avg, unit = "" }: Props) {
  if (!points.length) return <span className="sub">データなし</span>;
  const ys = points.map((p) => p[1]);
  let lo = Math.min(...ys, avg ?? Infinity), hi = Math.max(...ys, avg ?? -Infinity);
  const pad = (hi - lo) * 0.08 || 1;
  lo -= pad; hi += pad;
  const t0 = +new Date(points[0][0]);
  const t1 = +new Date(points[points.length - 1][0]) || t0 + 1;
  const X = (d: string) => P.l + ((+new Date(d) - t0) / (t1 - t0)) * (W - P.l - P.r);
  const Y = (v: number) => P.t + ((hi - v) / (hi - lo)) * (H - P.t - P.b);
  const path = points.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join("");

  // 年ラベル(近すぎるものは間引く)
  const years: { x: number; y: string }[] = [];
  const seen = new Set<string>();
  let lastX = -99;
  for (const [d] of points) {
    const y = d.slice(0, 4);
    if (seen.has(y)) continue;
    seen.add(y);
    const x = X(d);
    if (x - lastX > 30) { years.push({ x, y }); lastX = x; }
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img">
      {[0, 1, 2, 3, 4].map((i) => {
        const v = lo + ((hi - lo) * i) / 4, y = Y(v);
        return (
          <g key={i}>
            <line x1={P.l} x2={W - P.r} y1={y} y2={y} stroke="var(--line)" />
            <text x={P.l - 4} y={y + 3} textAnchor="end">{v.toFixed(unit ? 1 : 0)}{unit}</text>
          </g>
        );
      })}
      {years.map((t) => <text key={t.y} x={t.x} y={H - 5}>{t.y}</text>)}
      {avg != null && (
        <g>
          <line x1={P.l} x2={W - P.r} y1={Y(avg)} y2={Y(avg)} stroke="var(--warn)" strokeDasharray="4 3" />
          <text x={W - P.r} y={Y(avg) - 3} textAnchor="end" style={{ fill: "var(--warn)" }}>平均 {avg.toFixed(2)}{unit}</text>
        </g>
      )}
      <path d={path} fill="none" stroke="var(--acc)" strokeWidth={1.8} />
    </svg>
  );
}
