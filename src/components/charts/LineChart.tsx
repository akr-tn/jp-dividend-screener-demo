import type { Point } from "../../types";
import { H, PAD as P, W } from "./layout";

export interface RefLine {
  value: number;
  label: string;
  /** CSS変数など。省略時は --warn */
  color?: string;
  /** ラベルを左寄せにする(複数の線のラベルが重ならないように) */
  left?: boolean;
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

  // 基準線のラベルは、線の少し上。同じ側で近すぎるものは、少しずつ上にずらして、重ならないようにする
  const labelY = lines.map((l) => Y(l.value) - 3);
  for (const side of [true, false]) {
    const idx = lines.map((_, i) => i).filter((i) => !!lines[i].left === side).sort((a, b) => lines[b].value - lines[a].value);
    for (let k = 1; k < idx.length; k++) {
      const prev = labelY[idx[k - 1]];
      if (labelY[idx[k]] - prev < LABEL_GAP) labelY[idx[k]] = prev + LABEL_GAP;
    }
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
        <text key={l.label} x={l.left ? P.l + 4 : W - P.r} y={labelY[i]} textAnchor={l.left ? "start" : "end"}
          style={{ fill: l.color ?? "var(--warn)", stroke: "var(--card)", strokeWidth: 3, paintOrder: "stroke" }}>{l.label} {l.value.toFixed(2)}{unit}</text>
      ))}
    </svg>
  );
}
