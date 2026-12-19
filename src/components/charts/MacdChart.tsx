import { H, PAD, W } from "./layout";

interface Props {
  /** 横軸の日付(MACDの点と同じ並び) */
  dates: string[];
  macd: (number | null)[];
  signal: (number | null)[];
  hist: (number | null)[];
}

/**
 * MACDのグラフ。棒=ヒストグラム(MACD−シグナル。プラスは緑、マイナスは赤)、青の線=MACD、橙の線=シグナル。
 * 縦軸は、0を中心にした対称の範囲。値は、株価と同じ単位(円やドル)。
 */
export default function MacdChart({ dates, macd, signal, hist }: Props) {
  const n = dates.length;
  const vals = [...macd, ...signal, ...hist].filter((v): v is number => v != null);
  if (n < 2 || !vals.length) return <span className="sub">データなし</span>;
  const amax = Math.max(...vals.map(Math.abs)) * 1.12 || 1;
  const tick = (v: number) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString("ja-JP") : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2));
  const textW = (t: string) => t.length * 6.8;
  const P = { ...PAD, l: Math.max(PAD.l, Math.ceil(Math.max(textW(tick(amax)), textW(tick(-amax))) + 8)) };
  const X = (i: number) => P.l + (i / (n - 1)) * (W - P.l - P.r);
  const Y = (v: number) => P.t + ((amax - v) / (2 * amax)) * (H - P.t - P.b);
  const barW = Math.max(1, ((W - P.l - P.r) / n) * 0.7);
  const line = (vs: (number | null)[]) => {
    let d = "", pen = false;
    vs.forEach((v, i) => {
      if (v == null) { pen = false; return; }
      d += `${pen ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  };
  // 年ラベル(近すぎるものは間引く)
  const years: { x: number; y: string }[] = [];
  const seen = new Set<string>();
  let lastX = -99;
  dates.forEach((d, i) => {
    const y = d.slice(0, 4);
    if (seen.has(y)) return;
    seen.add(y);
    if (X(i) - lastX > 30) { years.push({ x: X(i), y }); lastX = X(i); }
  });
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="MACDのグラフ">
      {[amax, 0, -amax].map((v) => (
        <g key={v}>
          <line x1={P.l} x2={W - P.r} y1={Y(v)} y2={Y(v)} stroke={v === 0 ? "var(--mut)" : "var(--line)"} strokeDasharray={v === 0 ? "3 3" : undefined} />
          <text x={P.l - 4} y={Y(v) + 3} textAnchor="end">{v === 0 ? "0" : tick(v)}</text>
        </g>
      ))}
      {years.map((t) => <text key={t.y} x={t.x} y={H - 5}>{t.y}</text>)}
      {hist.map((v, i) => v == null ? null : (
        <rect key={i} x={X(i) - barW / 2} width={barW} y={Math.min(Y(0), Y(v))} height={Math.abs(Y(v) - Y(0))}
          fill={v >= 0 ? "var(--good)" : "var(--bad)"} fillOpacity={0.5} />
      ))}
      <path d={line(macd)} fill="none" stroke="var(--acc)" strokeWidth={1.5} />
      <path d={line(signal)} fill="none" stroke="var(--warn)" strokeWidth={1.5} />
    </svg>
  );
}
