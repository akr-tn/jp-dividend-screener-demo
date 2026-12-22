import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import type { Point } from "../../types";
import { H, PAD, W, nearestIndex, yRange } from "./layout";

export interface RefLine {
  value: number;
  label: string;
  /** CSS変数など。省略時は --warn */
  color?: string;
  /** 補助の線(目安ラインより細く、薄く出す) */
  faint?: boolean;
}

/** 背景に敷く帯(from〜to。to が無限大なら、上端まで)。縦軸の範囲には含めず、はみ出す分は、切る */
export interface Band {
  from: number;
  to: number;
  /** 塗りの濃さ(0〜1)。色は、--good */
  opacity: number;
}

/** 推移に重ねる、上下の線(ボリンジャーバンドなど)。日付ごとの、中心・上・下 */
export interface Envelope {
  points: { date: string; mid: number; upper: number; lower: number }[];
}

/** 推移に重ねる線(移動平均線など)。points と同じ並びの値(出せない点は null。null をはさんだ所は、線をつなげない) */
export interface Overlay {
  key: string;
  values: (number | null)[];
  /** CSS変数など */
  color: string;
  /** 破線の指定(省略時は実線) */
  dash?: string;
}

/** 基準線のラベル同士の、縦の最小の間隔(viewBox基準) */
const LABEL_GAP = 13;

interface Props {
  points: Point[];
  /** 基準線(平均・買い時ラインなど、任意) */
  lines?: RefLine[];
  /** 背景の帯(σの範囲など、任意) */
  bands?: Band[];
  /** 推移に重ねる帯(ボリンジャーバンドなど、任意)。縦軸の範囲には、含める */
  envelope?: Envelope;
  /** 推移に重ねる線(移動平均線など、任意)。縦軸の範囲には、含める */
  overlays?: Overlay[];
  /** この日付の縦線(期間の始まりなど、任意)。線より左は、少し暗くする */
  startMark?: { date: string; label: string };
  unit?: string;
  /** 触れた点の値の書き方(省略時は、unit があれば「1.23%」、なければ「1,234.5」)。株価なら「1,234円」など */
  format?: (v: number) => string;
}

/** 触れた点の日付(2026-12-19 → 2026/12/19) */
const dateText = (d: string) => d.slice(0, 10).replaceAll("-", "/");

export default function LineChart({ points, lines = [], bands = [], envelope, overlays = [], startMark, unit = "", format }: Props) {
  // 触れた点の番号。タッチでは、別の所に触れるまで残す。マウスでは、重ねている間だけ出す
  const [sel, setSel] = useState<number | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  useEffect(() => {
    if (sel == null) return;
    const away = (e: PointerEvent) => { if (!svgRef.current?.contains(e.target as Node)) setSel(null); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setSel(null); };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", away); document.removeEventListener("keydown", esc); };
  }, [sel]);
  if (!points.length) return <span className="sub">データなし</span>;
  const ys = points.map((p) => p[1]);
  const ref = [
    ...lines.map((l) => l.value),
    ...(envelope?.points.flatMap((e) => [e.upper, e.lower]) ?? []),
    ...overlays.flatMap((o) => o.values.filter((v): v is number => v != null)),
  ];
  const { lo, hi } = yRange(ys, ref);
  // 縦軸の目盛りの文字(「164.7円」など)が、左で切れないように、左の余白を、いちばん長い文字に合わせて広げる(最小は、共通の余白)
  const tickText = (v: number) => `${unit ? v.toFixed(1) : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("ja-JP") : v.toFixed(0)}${unit}`;
  const textW = (t: string) => [...t].reduce((a, c) => a + (c.charCodeAt(0) > 255 ? 12 : 6.8), 0);
  const P = { ...PAD, l: Math.max(PAD.l, Math.ceil(Math.max(...[0, 1, 2, 3, 4].map((i) => textW(tickText(lo + ((hi - lo) * i) / 4)))) + 8)) };
  const t0 = +new Date(points[0][0]);
  const t1 = +new Date(points[points.length - 1][0]) || t0 + 1;
  const X = (d: string) => P.l + ((+new Date(d) - t0) / (t1 - t0)) * (W - P.l - P.r);
  const Y = (v: number) => P.t + ((hi - v) / (hi - lo)) * (H - P.t - P.b);
  const env = envelope?.points ?? [];
  const lineOf = (key: "mid" | "upper" | "lower") => env.map((e, i) => `${i ? "L" : "M"}${X(e.date).toFixed(1)} ${Y(e[key]).toFixed(1)}`).join("");
  const envArea = env.length > 1
    ? `${lineOf("upper")}${[...env].reverse().map((e) => `L${X(e.date).toFixed(1)} ${Y(e.lower).toFixed(1)}`).join("")}Z`
    : "";
  const path = points.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join("");
  // 重ねる線: 値のある区間ごとに、つなげる(null の所で、いったん切る)
  const overlayPath = (vals: (number | null)[]) => {
    let d = "", pen = false;
    vals.forEach((v, i) => {
      if (v == null || !points[i]) { pen = false; return; }
      d += `${pen ? "L" : "M"}${X(points[i][0]).toFixed(1)} ${Y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  };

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

  const yTop = P.t, yBottom = H - P.b;
  const xs = points.map((p) => X(p[0]));
  const pick = (e: ReactPointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    if (!r.width) return;
    const i = nearestIndex(xs, ((e.clientX - r.left) / r.width) * W);
    if (i >= 0) setSel(i);
  };
  const valueText = (v: number) => format ? format(v) : unit ? `${v.toFixed(2)}${unit}` : v.toLocaleString("ja-JP", { maximumFractionDigits: 2 });
  const clampY = (v: number) => Math.min(yBottom, Math.max(yTop, Y(v)));
  return (
    <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="グラフ。触れると、その日の値を表示します"
      style={{ touchAction: "pan-y", userSelect: "none", WebkitUserSelect: "none", WebkitTapHighlightColor: "transparent" }}
      onPointerDown={pick}
      onPointerMove={(e) => { if (e.pointerType === "mouse" || e.buttons > 0) pick(e); }}
      onPointerLeave={(e) => { if (e.pointerType === "mouse") setSel(null); }}>
      {/* 背景の帯は、いちばん奥に(目盛りの線・基準線・推移の線は、その手前) */}
      {bands.map((b, i) => {
        const y0 = clampY(b.to), y1 = clampY(b.from);
        return y1 - y0 > 0.5 ? <rect key={i} x={P.l} y={y0} width={W - P.l - P.r} height={y1 - y0} fill="var(--good)" fillOpacity={b.opacity} stroke="var(--card)" strokeWidth={1} /> : null;
      })}
      {startMark && (() => {
        const x = X(startMark.date);
        return x > P.l + 1 && x < W - P.r ? (
          <rect x={P.l} y={yTop} width={x - P.l} height={yBottom - yTop} fill="var(--card)" fillOpacity={0.55} stroke="none" />
        ) : null;
      })()}
      {[0, 1, 2, 3, 4].map((i) => {
        const v = lo + ((hi - lo) * i) / 4, y = Y(v);
        return (
          <g key={i}>
            <line x1={P.l} x2={W - P.r} y1={y} y2={y} stroke="var(--line)" />
            <text x={P.l - 4} y={y + 3} textAnchor="end">{tickText(v)}</text>
          </g>
        );
      })}
      {years.map((t) => <text key={t.y} x={t.x} y={H - 5}>{t.y}</text>)}
      {/* 帯(ボリンジャーバンドなど)は、基準線・推移の線の奥に */}
      {envArea && <path d={envArea} fill="var(--acc)" fillOpacity={0.1} stroke="none" />}
      {envArea && <path d={lineOf("upper")} fill="none" stroke="var(--acc)" strokeOpacity={0.45} strokeWidth={1} />}
      {envArea && <path d={lineOf("lower")} fill="none" stroke="var(--acc)" strokeOpacity={0.45} strokeWidth={1} />}
      {envArea && <path d={lineOf("mid")} fill="none" stroke="var(--mut)" strokeWidth={1} strokeDasharray="3 3" />}
      {lines.map((l) => (
        <line key={l.label} x1={P.l} x2={W - P.r} y1={Y(l.value)} y2={Y(l.value)} stroke={l.color ?? "var(--warn)"}
          strokeDasharray={l.faint ? "2 3" : "4 3"} strokeOpacity={l.faint ? 0.7 : 1} />
      ))}
      {startMark && (() => {
        const x = X(startMark.date);
        return x > P.l + 1 && x < W - P.r ? (
          <g>
            <line x1={x} x2={x} y1={yTop} y2={yBottom} stroke="var(--fg)" strokeWidth={1.2} strokeDasharray="5 3" />
            <text x={x + 4} y={yTop + 10} textAnchor="start" style={{ fill: "var(--fg)", stroke: "var(--card)", strokeWidth: 3, paintOrder: "stroke" }}>{startMark.label}</text>
          </g>
        ) : null;
      })()}
      {overlays.map((o) => {
        const d = overlayPath(o.values);
        return d ? <path key={o.key} d={d} fill="none" stroke={o.color} strokeWidth={1.3} strokeDasharray={o.dash} /> : null;
      })}
      <path d={path} fill="none" stroke="var(--acc)" strokeWidth={1.8} />
      {/* ラベルは、推移の線より手前に。縁取りをして、線に重なっても読めるようにする */}
      {lines.map((l, i) => (
        <text key={l.label} x={P.l + 4} y={labelY[i]} textAnchor="start"
          style={{ fill: l.color ?? "var(--warn)", stroke: "var(--card)", strokeWidth: 3, paintOrder: "stroke" }}>{l.label} {l.value.toFixed(2)}{unit}</text>
      ))}
      {sel != null && points[sel] && (() => {
        // 触れた点: 縦の線・点・日付と値の吹き出し。吹き出しは、点のすぐ横(右端に近ければ左)の、上に置く
        const [d, v] = points[sel];
        const x = xs[sel], y = Y(v);
        const t1 = dateText(d), t2 = valueText(v);
        const bw = Math.ceil(Math.max(textW(t1), textW(t2)) + 14), bh = 34;
        const bx = Math.max(2, x + 8 + bw > W - P.r ? x - 8 - bw : x + 8), by = yTop + 2;
        return (
          <g pointerEvents="none">
            <line x1={x} x2={x} y1={yTop} y2={yBottom} stroke="var(--fg)" strokeOpacity={0.45} strokeWidth={1} strokeDasharray="3 3" />
            <circle cx={x} cy={y} r={3.5} fill="var(--acc)" stroke="var(--card)" strokeWidth={1.5} />
            <rect x={bx} y={by} width={bw} height={bh} rx={5} fill="var(--card)" stroke="var(--mut)" strokeOpacity={0.6} />
            <text x={bx + 7} y={by + 13} textAnchor="start">{t1}</text>
            <text x={bx + 7} y={by + 28} textAnchor="start" style={{ fill: "var(--fg)", fontWeight: 700 }}>{t2}</text>
          </g>
        );
      })()}
    </svg>
  );
}
