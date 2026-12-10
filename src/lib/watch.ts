import type { Stock } from "../types";

/** ウォッチ銘柄のチェックリストで、○(満たす)の数 */
export const passCount = (s: Stock): number => (s.checklist ?? []).filter((c) => c.ok === true).length;

export type WatchSortKey = "code" | "name" | "pass";
export type WatchSortDir = 1 | -1;   // 1=昇順、-1=降順

/** 列を初めて押したときの並び順。コード・銘柄名は昇順、○の数は多い順 */
export const defaultWatchDir = (k: WatchSortKey): WatchSortDir => (k === "pass" ? -1 : 1);

const ja = new Intl.Collator("ja");
const byCode = new Intl.Collator("en");   // コードは4桁固定なので、文字列として比べる(285A は 2849 と 2860 の間に入る)

/** 同順位のときは、コード順にして、並びが揺れないようにする */
export function sortWatch(rows: Stock[], key: WatchSortKey, dir: WatchSortDir): Stock[] {
  const cmp = (a: Stock, b: Stock): number =>
    key === "code" ? byCode.compare(a.code, b.code)
    : key === "name" ? ja.compare(a.name, b.name)
    : passCount(a) - passCount(b);
  return [...rows].sort((a, b) => cmp(a, b) * dir || byCode.compare(a.code, b.code));
}
