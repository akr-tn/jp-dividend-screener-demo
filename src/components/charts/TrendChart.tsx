import type { Trend } from "../../types";
import { axisRange, hasValues } from "../../lib/trends";
import { H, PAD as P, W } from "./layout";

export interface TrendSeries {
  key: keyof Trend;
  label: string;
  color: string;
  /** bar=棒、line=折れ線(省略は棒) */
  kind?: "bar" | "line";
}

interface Props {
  rows: Trend[];
  series: TrendSeries[];
  /** 数値の表示(縦軸・値のラベル・ホバー) */
  fmt: (v: number) => string;
  /** 棒の値を、棒の上に出す(棒が多いと重なるので、系列が2つ以内のとき) */
  labels?: boolean;
}

/**
 * 決算期ごとの推移のグラフ(棒と折れ線を、組み合わせられる)。横軸は決算期、縦軸は、0を含む(マイナスは、0の線の下)。
 * 取れない値の年は、棒を出さず、折れ線は、その年を飛ばしてつなぐ。系列の値が1つもなければ、その系列は出さない。
 */
export default function TrendChart({ rows, series, fmt, labels = true }: Props) {
  const shown = series.filter((s) => hasValues(rows, s.key));
  if (!rows.length || !shown.length) return <span className="sub">データなし</span>;
  const bars = shown.filter((s) => s.kind !== "line"), lines = shown.filter((s) => s.kind === "line");
  const vals = shown.flatMap((s) => rows.map((r) => r[s.key]).filter((v): v is number => typeof v === "number"));
  const { lo, hi } = axisRange(vals, bars.length > 0 || vals.some((v) => v < 0));
  const top = 14, plotH = H - top - P.b, plotW = W - P.l - P.r;
  const y = (v: number) => top + (1 - (v - lo) / (hi - lo)) * plotH;
  const band = plotW / rows.length, gw = Math.min(band - 8, 26 * Math.max(bars.length, 1)), bw = bars.length ? gw / bars.length : 0;
  const cx = (i: number) => P.l + band * (i + 0.5);
  const ticks = Array.from(new Set([hi, lo, 0].filter((t) => t >= lo && t <= hi).map((t) => Math.round(t * 1000) / 1000)));
  const showLabels = labels && bars.length <= 2;
  return (
    <>
      <svg viewBox={`0 0 ${W} ${H}`} role="img">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} stroke="var(--line)" strokeDasharray={t === 0 ? undefined : "3 3"} />
            <text x={P.l - 4} y={y(t) + 3} textAnchor="end">{fmt(t)}</text>
          </g>
        ))}
        {rows.map((r, i) => <text key={r.year} x={cx(i)} y={H - 5} textAnchor="middle">{r.year}</text>)}
        {bars.map((s, k) => rows.map((r, i) => {
          const v = r[s.key];
          if (typeof v !== "number") return null;
          const x = cx(i) - gw / 2 + k * bw, y0 = y(0), y1 = y(v);
          return (
            <g key={`${s.key}${r.year}`}>
              <rect x={x + 1} y={Math.min(y0, y1)} width={Math.max(bw - 2, 1)} height={Math.max(Math.abs(y0 - y1), 1)} fill={s.color} rx={2}><title>{`${r.year}年 ${s.label}: ${fmt(v)}`}</title></rect>
              {showLabels && <text x={x + bw / 2} y={v >= 0 ? Math.min(y0, y1) - 3 : Math.max(y0, y1) + 10} textAnchor="middle">{fmt(v)}</text>}
            </g>
          );
        }))}
        {lines.map((s, k) => {
          const pts = rows.map((r, i) => ({ v: r[s.key], x: cx(i), r })).filter((p): p is { v: number; x: number; r: Trend } => typeof p.v === "number");
          return (
            <g key={s.key}>
              <polyline fill="none" stroke={s.color} strokeWidth={2} points={pts.map((p) => `${p.x},${y(p.v)}`).join(" ")} />
              {pts.map((p) => (
                <g key={p.r.year}>
                  <circle cx={p.x} cy={y(p.v)} r={3} fill={s.color}><title>{`${p.r.year}年 ${s.label}: ${fmt(p.v)}`}</title></circle>
                  {labels && <text x={p.x} y={y(p.v) + (k % 2 === 0 ? -7 : 14)} textAnchor="middle">{fmt(p.v)}</text>}
                </g>
              ))}
            </g>
          );
        })}
      </svg>
      <ul className="tr-legend">
        {shown.map((s) => <li key={s.key}><i style={{ background: s.color }} />{s.label}</li>)}
      </ul>
    </>
  );
}
