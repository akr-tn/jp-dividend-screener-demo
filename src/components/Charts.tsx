import type { AnnualDividend, Point } from "../types";

const W = 480, H = 200;
const P = { l: 40, r: 8, t: 8, b: 20 };

export function LineChart({ points, avg, unit = "" }: { points: Point[]; avg?: number | null; unit?: string }) {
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

export function BarChart({ rows }: { rows: AnnualDividend[] }) {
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
