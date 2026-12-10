import type { Stock } from "../types";

/** ウォッチ銘柄のチェックリストで、○(満たす)の数 */
export const passCount = (s: Stock): number => (s.checklist ?? []).filter((c) => c.ok === true).length;

export type WatchSortKey = "code" | "name" | "pass" | "yield" | "guide";
export type WatchSortDir = 1 | -1;   // 1=昇順、-1=降順

/** 列を初めて押したときの並び順。コード・銘柄名は昇順、○の数・利回り・目安利回りは大きい順 */
export const defaultWatchDir = (k: WatchSortKey): WatchSortDir => (k === "code" || k === "name" ? 1 : -1);

const ja = new Intl.Collator("ja");
const byCode = new Intl.Collator("en");   // コードは4桁固定なので、文字列として比べる(285A は 2849 と 2860 の間に入る)

/** 並べ替えに使う数値。利回りは、現在の利回り(yield)と、目安利回り(buy_yield)。取れない銘柄は null */
const numOf = (s: Stock, key: "yield" | "guide"): number | null => (key === "yield" ? s.metrics.yield : s.metrics.buy_yield) ?? null;

/** 同順位のときは、コード順にして、並びが揺れないようにする。利回りが取れない銘柄は、昇順・降順のどちらでも最後に置く */
export function sortWatch(rows: Stock[], key: WatchSortKey, dir: WatchSortDir): Stock[] {
  const tie = (a: Stock, b: Stock) => byCode.compare(a.code, b.code);
  if (key === "yield" || key === "guide") {
    return [...rows].sort((a, b) => {
      const x = numOf(a, key), y = numOf(b, key);
      if (x === null || y === null) return x === y ? tie(a, b) : x === null ? 1 : -1;
      return (x - y) * dir || tie(a, b);
    });
  }
  const cmp = (a: Stock, b: Stock): number =>
    key === "code" ? byCode.compare(a.code, b.code)
    : key === "name" ? ja.compare(a.name, b.name)
    : passCount(a) - passCount(b);
  return [...rows].sort((a, b) => cmp(a, b) * dir || tie(a, b));
}
