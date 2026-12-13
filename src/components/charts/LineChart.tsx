import type { Point } from "../../types";
import { H, PAD as P, W } from "./layout";

export interface RefLine {
  value: number;
  label: string;
  /** CSS変数など。省略時は --warn */
  color?: string;
  /** 補助の線(目安ラインより細く、薄く出す) */
  faint?: boolean;
}

/** 基準線のラベル同士の、縦の最小の間隔(viewBox基準) */
const LABEL_GAP = 11;

interface Props {
  points: Point[];
  /** 基準線(平均・買い時ラインなど、任意) */
  lines?: RefLine[];
  unit?: string;
}

export default function LineChart({ points, lines = [], unit = "" }: Props) {
  if (!points.length) return <span className="sub">データなし</span>;
  const ys = points.map((p) => p[1]);
  const ref = lines.map((l) => l.value);
  let lo = Math.min(...ys, ...ref), hi = Math.max(...ys, ...ref);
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

  // 基準線のラベルは、左側に、線の少し上に置く(右側は、最新の推移の線が、隠れるため)。
  // 線が近くて重なるときは、互いに離す方向に、少しずつずらす(ずれた分、線との位置が離れる)
  const labelY = lines.map((l) => Y(l.value) - 3);
  const order = lines.map((_, i) => i).sort((a, b) => lines[b].value - lines[a].value);   // 上(高い値)から
  for (let n = 0; n < 30 && order.length; n++) {
    let moved = false;
    for (let k = 1; k < order.length; k++) {
      const up = order[k - 1], down = order[k];
      const gap = labelY[down] - labelY[up];
      if (gap < LABEL_GAP - 0.01) {
        const d = (LABEL_GAP - gap) / 2;
        labelY[up] -= d; labelY[down] += d; moved = true;
      }
    }
    if (labelY[order[0]] < P.t + 9) { labelY[order[0]] = P.t + 9; moved = true; }   // 一番上のラベルが、枠から出ないように
    if (!moved) break;
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img">
      {[0, 1, 2, 3, 4].map((i) => {
        const v = lo + ((hi - lo) * i) / 4, y = Y(v);
        return (
          <g key={i}>
            <line x1={P.l} x2={W - P.r} y1={y} y2={y} stroke="var(--line)" />
            <text x={P.l - 4} y={y + 3} textAnchor="end">{unit ? v.toFixed(1) : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("ja-JP") : v.toFixed(0)}{unit}</text>
          </g>
        );
      })}
      {years.map((t) => <text key={t.y} x={t.x} y={H - 5}>{t.y}</text>)}
      {lines.map((l) => (
        <line key={l.label} x1={P.l} x2={W - P.r} y1={Y(l.value)} y2={Y(l.value)} stroke={l.color ?? "var(--warn)"}
          strokeDasharray={l.faint ? "2 3" : "4 3"} strokeOpacity={l.faint ? 0.7 : 1} />
      ))}
      <path d={path} fill="none" stroke="var(--acc)" strokeWidth={1.8} />
      {/* ラベルは、推移の線より手前に。縁取りをして、線に重なっても読めるようにする */}
      {lines.map((l, i) => (
        <text key={l.label} x={P.l + 4} y={labelY[i]} textAnchor="start"
          style={{ fill: l.color ?? "var(--warn)", stroke: "var(--card)", strokeWidth: 3, paintOrder: "stroke" }}>{l.label} {l.value.toFixed(2)}{unit}</text>
      ))}
    </svg>
  );
}
