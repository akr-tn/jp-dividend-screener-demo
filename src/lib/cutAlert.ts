import type { Stock } from "../types";
import type { Disclosure } from "./notice";

/** ウォッチ銘柄の、減配・無配の印。red = これから減る・出ていない、past = 直近の確定した期で減った */
export interface CutAlert { label: "無配予想" | "無配" | "減配予想" | "減配発表" | "前期減配"; level: "red" | "past"; reason: string }

export const DISCLOSURE_DAYS = 90;   // 減配の開示を、印にする日数
const yen = (v: number) => `${Number(v.toFixed(2))}円`;

/** 1銘柄の減配・無配の印。当てはまるもののうち、いちばん重いもの。なければ null。pipeline/changes.py の cut_state と、同じ考え方 */
export function cutAlert(s: Stock, disclosures: readonly Disclosure[] = [], today: Date = new Date()): CutAlert | null {
  const m = s.metrics;
  const paid = !!m.dividend_last;                                  // 一度も配当を出していない銘柄は、無配の印を付けない
  const company = m.est_src === "company" && m.est_dividend != null;
  if (paid && company && m.est_dividend === 0) return { label: "無配予想", level: "red", reason: "決算短信の今期の予想が、0円です" };
  if (paid && !m.ttm_dividend) return { label: "無配", level: "red", reason: "直近12か月に、配当がありません" };
  const base = m.fy_base || m.fy_dividend;                         // 特別配当らしい上乗せは、除いて比べる
  if (company && base && m.est_dividend! < base * 0.999) {
    return { label: "減配予想", level: "red", reason: `決算短信の今期の予想 ${yen(m.est_dividend!)} が、前期の ${yen(base)} より少ない` };
  }
  const since = new Date(today.getTime() - DISCLOSURE_DAYS * 86400000).toISOString().slice(0, 10);
  const d = disclosures.find((x) => x.code === s.code && x.kind === "down" && x.t.slice(0, 10) >= since);
  if (d) return { label: "減配発表", level: "red", reason: `${d.t.slice(0, 10)} の開示: ${d.title}` };
  if ((m.div_chg_fy ?? 0) < 0) return { label: "前期減配", level: "past", reason: `直近の確定した期の年間配当が、その前の期より ${Math.abs(m.div_chg_fy!).toFixed(1)}% 少ない` };
  return null;
}
