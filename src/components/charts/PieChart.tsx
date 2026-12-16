import { arcPath, orderedSlices, pieSlices, type OrderedShare, type Share } from "../../lib/pie";

const SIZE = 120, C = SIZE / 2, R = 54;

/** 比率の円グラフ(12時から時計回り、比率の大きい順。小さい項目は「その他」にまとめる) */
export default function PieChart({ rows, label, ordered }: { rows?: Share[]; label: string; /** 順番・色が決まっている項目(あれば、rows の代わりに、この順で描く) */ ordered?: OrderedShare[] }) {
  const slices = ordered ? orderedSlices(ordered) : pieSlices(rows ?? []);
  if (!slices.length) return null;
  const summary = slices.map((s) => `${s.label} ${(s.weight * 100).toFixed(0)}%`).join("、");
  return (
    <svg className="pie" viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={`${label}: ${summary}`}>
      {slices.length === 1
        ? <circle cx={C} cy={C} r={R} fill={slices[0].color}><title>{slices[0].label} 100%</title></circle>
        : slices.map((s) => (
          <path key={s.label} d={arcPath(C, C, R, s.from, s.to)} fill={s.color} stroke="var(--card)" strokeWidth={1.5}>
            <title>{s.label} {(s.weight * 100).toFixed(1)}%</title>
          </path>
        ))}
    </svg>
  );
}
