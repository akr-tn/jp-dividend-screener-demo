export type BoardUnit = "d" | "w" | "m";
export interface BoardSeries { f: string; v: number[] }
export interface BoardData { s: Record<string, BoardSeries> }

export const UNIT_LABEL: Record<BoardUnit, string> = { d: "日足", w: "週足", m: "月足" };
export const UNIT_SPAN: Record<BoardUnit, string> = { d: "直近60営業日", w: "直近52週", m: "直近60か月" };

/** 前の営業日の終値からの変化(%)。日足の最後の2点から。出せなければ null */
export function dayChange(daily: BoardSeries | undefined): number | null {
  const v = daily?.v;
  if (!v || v.length < 2 || !v[v.length - 2]) return null;
  return (v[v.length - 1] / v[v.length - 2] - 1) * 100;
}

/** 前日比の大きさの段階(背景の濃さ)。0=変わらず、1=0.5%未満、2=1.5%未満、3=3%未満、4=3%以上 */
export function changeLevel(change: number | null): 0 | 1 | 2 | 3 | 4 {
  const a = change == null ? 0 : Math.abs(change);
  return a === 0 ? 0 : a < 0.5 ? 1 : a < 1.5 ? 2 : a < 3 ? 3 : 4;
}

const NEAR = 0.15;    // 目安株価が、期間の値幅の外でも、15%以内なら、点線を出す

export interface Chart {
  /** 折れ線の点("x,y"の並び) */
  points: string;
  /** 目安株価の点線の高さ。離れすぎ・なしは null */
  targetY: number | null;
}

/** 折れ線グラフ(幅 w・高さ h の座標)。上下に少し余白。全部同じ値なら、まん中 */
export function chartLine(v: number[], target: number | null | undefined, w = 100, h = 40): Chart {
  if (v.length < 2) return { points: "", targetY: null };
  let min = Math.min(...v), max = Math.max(...v);
  const show = target != null && target >= min * (1 - NEAR) && target <= max * (1 + NEAR);
  if (show) { min = Math.min(min, target); max = Math.max(max, target); }
  const y = (x: number) => +(max === min ? h / 2 : h * 0.08 + h * 0.84 * (1 - (x - min) / (max - min))).toFixed(2);
  return { points: v.map((x, i) => `${+((i / (v.length - 1)) * w).toFixed(2)},${y(x)}`).join(" "), targetY: show ? y(target) : null };
}
