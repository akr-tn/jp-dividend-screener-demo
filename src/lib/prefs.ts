import type { SortDir, SortKey } from "./stocks";
import { defaultFilters, type Filters } from "./stocks";

/** 一覧の表示設定(タブ・絞り込み・並び順)。詳細画面から戻っても、再読み込みしても残す */
export interface ListPrefs {
  view: "all" | "quality";
  /** simple=かんたん(横にスクロールしない)、full=すべての列(銘柄を左に固定)、legacy=従来(この変更の前の表。比較用) */
  layout: "simple" | "full" | "legacy";
  /** onlyQuality は view から決まるので、ここでは使わない */
  filters: Filters;
  sortKey: SortKey;
  sortDir: SortDir;
}

export const PREFS_KEY = "list-prefs-v1";

const bool = (v: unknown, d: boolean) => (typeof v === "boolean" ? v : d);
const num = (v: unknown, d: number) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? v : d);

/** 保存された値(信用できない)を検証して、ListPrefs にする。形が合わない項目は初期値に戻す。 */
export function normalizePrefs(raw: unknown, fallback: ListPrefs, isSortKey: (k: string) => k is SortKey): ListPrefs {
  if (typeof raw !== "object" || raw === null) return fallback;
  const r = raw as Record<string, unknown>;
  const f = (typeof r.filters === "object" && r.filters !== null ? r.filters : {}) as Record<string, unknown>;
  const d = defaultFilters;
  const view = r.view === "quality" ? "quality" : "all";
  return {
    view,
    layout: r.layout === "full" || r.layout === "legacy" ? r.layout : "simple",
    filters: {
      query: typeof f.query === "string" ? f.query : d.query,
      minYield: num(f.minYield, d.minYield),
      minNocut: num(f.minNocut, d.minNocut),
      minCap: num(f.minCap, d.minCap),
      onlyBuy: bool(f.onlyBuy, d.onlyBuy),
      onlyFav: bool(f.onlyFav, d.onlyFav),
      onlyQuality: false,
      size: f.size === "大型" || f.size === "中型" || f.size === "小型" ? f.size : "",
      style: f.style === "ディフェンシブ" || f.style === "景気敏感" || f.style === "中間" ? f.style : "",
    },
    sortKey: typeof r.sortKey === "string" && isSortKey(r.sortKey) ? r.sortKey : fallback.sortKey,
    sortDir: r.sortDir === 1 || r.sortDir === -1 ? r.sortDir : fallback.sortDir,
  };
}
