import type { Position } from "./holdings";

/** month: 権利落ちの月で見る / 受け取りの月(目安)で見る */
export type CalMode = "ex" | "pay";

/** 受け取りの月の目安: 日本株・J-REITは、権利落ちの約3か月後(期末・中間とも、決算の約3か月後)。米国株・ETFは、同じ月(権利落ちの数日〜数週間後) */
export const PAY_SHIFT: Record<Position["kind"], number> = { stock: 3, reit: 3, etf: 0, ustock: 0, fund: 0, other: 0 };

/** 月の中の1銘柄: その月に入る額(税引後)と、権利落ちの月・受け取りの月(目安)。どちらの見方でも、両方の月を持つ */
export interface CalItem { name: string; amount: number; exMonth: number; payMonth: number }
export interface CalCell { month: number; amount: number; items: CalItem[] }
export interface DivCalendar {
  /** 1〜12月(必ず12個) */
  months: CalCell[];
  /** 月に割り振れた、年間配当(税引後)の合計 */
  total: number;
  /** 配当はあるが、月の情報がなく、割り振れなかった銘柄(古いデータ・取得できなかった銘柄) */
  unknown: Position[];
}

const calOf = (p: Position): [number, number][] | null => {
  const c = p.stock?.metrics.div_cal ?? p.etf?.metrics.div_cal ?? p.reit?.metrics.div_cal;
  return c && c.length ? c : null;
};

/**
 * 保有の配当を、月ごとに割り振る(税引後)。各銘柄の、直近12か月の配当の「月ごとの割合」で、いまの基準(実績/予想)の年間配当を割る。
 * 特別配当があった年は、その月に偏る。受け取りの月は、権利落ち月からの目安のずらし(PAY_SHIFT)。
 */
export function dividendCalendar(ps: Position[], mode: CalMode): DivCalendar {
  const months: CalCell[] = Array.from({ length: 12 }, (_, i) => ({ month: i + 1, amount: 0, items: [] }));
  const unknown: Position[] = [];
  for (const p of ps) {
    const div = p.dividendAfterTax;
    if (div == null || div <= 0) continue;
    const cal = calOf(p);
    const sum = cal ? cal.reduce((a, [, v]) => a + v, 0) : 0;
    if (!cal || sum <= 0) { unknown.push(p); continue; }
    const shift = mode === "pay" ? PAY_SHIFT[p.kind] : 0;
    for (const [m, v] of cal) {
      const to = ((m - 1 + shift) % 12 + 12) % 12;
      const amt = div * (v / sum);
      months[to].amount += amt;
      months[to].items.push({ name: p.name, amount: amt, exMonth: m, payMonth: ((m - 1 + PAY_SHIFT[p.kind]) % 12 + 12) % 12 + 1 });
    }
  }
  for (const c of months) c.items.sort((a, b) => b.amount - a.amount);
  return { months, total: months.reduce((a, c) => a + c.amount, 0), unknown };
}
