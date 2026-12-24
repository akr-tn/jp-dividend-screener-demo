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

/** 塗りつぶしのグラフの点(幅 w・高さ h の座標)。上下に少し余白。全部同じ値なら、まん中 */
export function areaPoints(v: number[], w = 100, h = 100): string {
  if (v.length < 2) return "";
  const min = Math.min(...v), max = Math.max(...v);
  return v.map((x, i) => {
    const y = max === min ? h / 2 : h * 0.1 + (h * 0.85) * (1 - (x - min) / (max - min));
    return `${+((i / (v.length - 1)) * w).toFixed(2)},${+y.toFixed(2)}`;
  }).join(" ");
}
