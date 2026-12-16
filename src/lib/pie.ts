/** 円グラフ・比率の棒に出す、1項目(weight は、合計が1でなくてもよい) */
export interface Share { label: string; weight: number }

/** 円グラフの色(明るい・暗いどちらの背景でも見分けられる、彩度のある色)。8色+「その他」のグレー */
export const PIE_COLORS = ["#2563eb", "#16a34a", "#f59e0b", "#dc2626", "#7c3aed", "#0891b2", "#db2777", "#65a30d"];
export const PIE_OTHER = "#94a3b8";
export const PIE_MAX_SLICES = 8;

export interface Slice { label: string; weight: number; color: string; /** 開始・終了の角度(0〜1。12時の位置が0、時計回り) */ from: number; to: number }

/**
 * 比率の一覧を、円グラフの扇形にする。比率の大きい順に、最大 PIE_MAX_SLICES 個まで色を分け、残りは「その他」にまとめる。
 * 合計が1でなくても、合計を1に取り直す。比率が0以下の項目は除く。
 */
export function pieSlices(rows: Share[], maxSlices = PIE_MAX_SLICES): Slice[] {
  const rs = rows.filter((r) => r.weight > 0).sort((a, b) => b.weight - a.weight);
  const total = rs.reduce((a, r) => a + r.weight, 0);
  if (!total) return [];
  const head = rs.length > maxSlices ? rs.slice(0, maxSlices - 1) : rs;
  const tail = rs.length > maxSlices ? rs.slice(maxSlices - 1) : [];
  const items = head.map((r, i) => ({ label: r.label, weight: r.weight, color: PIE_COLORS[i % PIE_COLORS.length] }));
  if (tail.length) items.push({ label: "その他", weight: tail.reduce((a, r) => a + r.weight, 0), color: PIE_OTHER });
  let acc = 0;
  return items.map((it) => {
    const from = acc / total;
    acc += it.weight;
    return { ...it, from, to: acc / total };
  });
}

/** 凡例用: 各項目の色(「その他」にまとめた項目は、グレー) */
export function colorOf(rows: Share[], maxSlices = PIE_MAX_SLICES): Map<string, string> {
  const sl = pieSlices(rows, maxSlices);
  const named = new Map(sl.map((s) => [s.label, s.color]));
  const out = new Map<string, string>();
  for (const r of rows) out.set(r.label, named.get(r.label) ?? PIE_OTHER);
  return out;
}

/** 扇形のSVGのパス。中心(cx,cy)・半径r。from/to は 0〜1(12時から時計回り)。ほぼ全周のときは、呼び出し側で円にする */
export function arcPath(cx: number, cy: number, r: number, from: number, to: number): string {
  const a = (t: number) => t * 2 * Math.PI - Math.PI / 2;
  const x = (t: number) => (cx + r * Math.cos(a(t))).toFixed(2);
  const y = (t: number) => (cy + r * Math.sin(a(t))).toFixed(2);
  const large = to - from > 0.5 ? 1 : 0;
  return `M${cx} ${cy}L${x(from)} ${y(from)}A${r} ${r} 0 ${large} 1 ${x(to)} ${y(to)}Z`;
}

/** 色・順番が決まっている項目(利回りの帯など。比率の大きい順には、並べ替えない) */
export interface OrderedShare { label: string; weight: number; color: string }

/** 与えた順のまま、12時から時計回りに扇形にする。比率が0以下の項目は除く。合計は、1に取り直す */
export function orderedSlices(rows: OrderedShare[]): Slice[] {
  const rs = rows.filter((r) => r.weight > 0);
  const total = rs.reduce((a, r) => a + r.weight, 0);
  if (!total) return [];
  let acc = 0;
  return rs.map((r) => {
    const from = acc / total;
    acc += r.weight;
    return { ...r, from, to: acc / total };
  });
}
