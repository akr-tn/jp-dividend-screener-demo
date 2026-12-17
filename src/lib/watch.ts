import type { Stock } from "../types";
import { yieldFor, type DivBasis } from "./dividend";
import { finalScore } from "./finalScore";

/** ウォッチ銘柄のチェックリストで、○(満たす)の数 */
export const passCount = (s: Stock): number => (s.checklist ?? []).filter((c) => c.ok === true).length;

export const WATCH_SORT_KEYS = ["code", "name", "pass", "yield", "total", "final"] as const;
export type WatchSortKey = (typeof WATCH_SORT_KEYS)[number];
export type WatchSortDir = 1 | -1;   // 1=昇順、-1=降順
export interface WatchSort { key: WatchSortKey; dir: WatchSortDir }
/** 初めは、○の多い順 */
export const defaultWatchSort: WatchSort = { key: "pass", dir: -1 };

/** 列を初めて押したときの並び順。コード・銘柄名は昇順、○の数・利回り・総合は大きい順 */
export const defaultWatchDir = (k: WatchSortKey): WatchSortDir => (k === "code" || k === "name" ? 1 : -1);

const ja = new Intl.Collator("ja");
const byCode = new Intl.Collator("en");   // コードは4桁固定なので、文字列として比べる(285A は 2849 と 2860 の間に入る)

/** 同順位のときは、コード順にして、並びが揺れないようにする。利回りが取れない銘柄は、昇順・降順のどちらでも最後に置く */
export function sortWatch(rows: Stock[], key: WatchSortKey, dir: WatchSortDir, basis: DivBasis = "actual"): Stock[] {
  const tie = (a: Stock, b: Stock) => byCode.compare(a.code, b.code);
  if (key === "yield") {
    return [...rows].sort((a, b) => {
      const x = yieldFor(a, basis), y = yieldFor(b, basis);
      if (x === null || y === null) return x === y ? tie(a, b) : x === null ? 1 : -1;
      return (x - y) * dir || tie(a, b);
    });
  }
  const cmp = (a: Stock, b: Stock): number =>
    key === "code" ? byCode.compare(a.code, b.code)
    : key === "name" ? ja.compare(a.name, b.name)
    : key === "total" ? a.signal.score - b.signal.score
    : key === "final" ? (finalScore(a) ?? -1) - (finalScore(b) ?? -1)
    : passCount(a) - passCount(b);
  return [...rows].sort((a, b) => cmp(a, b) * dir || tie(a, b));
}
