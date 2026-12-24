import type { SortDir, SortKey } from "./stocks";
import { isDivBasis, type DivBasis } from "./dividend";
import { defaultFilters, type Filters } from "./stocks";
import { isPresetId } from "./presets";
import { isPolicyType } from "./policy";
import { WATCH_SORT_KEYS, type WatchSort } from "./watch";

/** 一覧の表示設定(絞り込み・並び順・かんたん/くわしく)。詳細画面から戻っても、再読み込みしても残す */
export interface ListPrefs {
  /** simple=かんたん(横にスクロールしない)、full=くわしく(すべての列。銘柄を左に固定) */
  layout: "simple" | "full";
  /** 「すべて」「ウォッチ」を、チャート(1銘柄=1枚)で見る */
  board: boolean;
  boardUnit: "d" | "w" | "m";
  /** チャート表示の背景。淡色(画面の明暗に合わせる)か、紺 */
  boardTheme: "light" | "navy";
  /** all=すべて、watch=ウォッチ銘柄(分析用のチェックリスト)、etf=米国ETF、ustock=米国の個別株(どちらも日本株とは別のデータ) */
  view: "all" | "watch" | "etf" | "ustock" | "reit" | "portfolio" | "notice" | "glossary" | "test";
  filters: Filters;
  sortKey: SortKey;
  sortDir: SortDir;
  /** ウォッチタブの並び順(「すべて」とは別に持つ) */
  watchSort: WatchSort;
  /** 配当の基準。actual=直近12か月の実績、forecast=会社の予想。利回りの列・最低利回り・利回りの並び替え・ポートフォリオの年間配当に使う */
  divBasis: DivBasis;
}

export const PREFS_KEY = "list-prefs-v1";

const bool = (v: unknown, d: boolean) => (typeof v === "boolean" ? v : d);
const num = (v: unknown, d: number) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? v : d);

function normalizeWatchSort(raw: unknown, fallback: WatchSort): WatchSort {
  if (typeof raw !== "object" || raw === null) return fallback;
  const w = raw as Record<string, unknown>;
  const key = (WATCH_SORT_KEYS as readonly unknown[]).includes(w.key) ? (w.key as WatchSort["key"]) : fallback.key;
  return { key, dir: w.dir === 1 || w.dir === -1 ? w.dir : fallback.dir };
}

/** 保存された値(信用できない)を検証して、ListPrefs にする。形が合わない項目は初期値に戻す。 */
export function normalizePrefs(raw: unknown, fallback: ListPrefs, isSortKey: (k: string) => k is SortKey): ListPrefs {
  if (typeof raw !== "object" || raw === null) return fallback;
  const r = raw as Record<string, unknown>;
  const f = (typeof r.filters === "object" && r.filters !== null ? r.filters : {}) as Record<string, unknown>;
  const d = defaultFilters;
  return {
    view: r.view === "watch" || r.view === "etf" || r.view === "ustock" || r.view === "reit" || r.view === "portfolio" || r.view === "notice" || r.view === "glossary" || r.view === "test" ? r.view : "all",
    layout: r.layout === "full" || r.layout === "legacy" ? "full" : "simple",   // legacy は、以前あった「従来」表示(くわしくに統合した)
    board: r.board === true,
    boardUnit: r.boardUnit === "w" || r.boardUnit === "m" ? r.boardUnit : "d",
    boardTheme: r.boardTheme === "navy" ? "navy" : "light",
    filters: {
      query: typeof f.query === "string" ? f.query : d.query,
      minYield: num(f.minYield, d.minYield),
      minNocut: num(f.minNocut, d.minNocut),
      minCap: num(f.minCap, d.minCap),
      minPass: num(f.minPass, d.minPass),
      minFinal: num(f.minFinal, d.minFinal),
      onlyBuy: bool(f.onlyBuy, d.onlyBuy),
      onlyFav: bool(f.onlyFav, d.onlyFav),
      onlyHeld: bool(f.onlyHeld, d.onlyHeld),
      onlyLongTerm: bool(f.onlyLongTerm, false),
      onlyLowRisk: bool(f.onlyLowRisk, false),
      noHighRisk: bool(f.noHighRisk, false),
      onlyQuality: bool(f.onlyQuality, false) || r.view === "quality",   // 以前は「優良銘柄」のタブ(view)だった。タブをなくして、絞り込みの「優良のみ」にした
      size: f.size === "大型" || f.size === "中型" || f.size === "小型" ? f.size : "",
      cause: f.cause === "increase" || f.cause === "drop" ? f.cause : "",
      market: f.market === "プライム" || f.market === "スタンダード" || f.market === "グロース" ? f.market : "",
      policyType: isPolicyType(f.policyType) ? f.policyType : "",
      debtFree: f.debtFree === "free" || f.debtFree === "net" ? f.debtFree : "",
      sector: typeof f.sector === "string" && f.sector.length <= 40 ? f.sector : "",   // 業種の名前。データにない名前でも、そのまま持つ(選択肢にない名前は、画面側で足す)
      fyMonth: typeof f.fyMonth === "number" && Number.isInteger(f.fyMonth) && f.fyMonth >= 1 && f.fyMonth <= 12 ? f.fyMonth : 0,
      earnDays: typeof f.earnDays === "number" && f.earnDays > 0 && f.earnDays <= 366 ? Math.round(f.earnDays) : 0,
      preset: isPresetId(f.preset) ? f.preset : "",
      style: f.style === "ディフェンシブ" || f.style === "景気敏感" || f.style === "中間" ? f.style : "",
    },
    sortKey: typeof r.sortKey === "string" && isSortKey(r.sortKey) ? r.sortKey : fallback.sortKey,
    sortDir: r.sortDir === 1 || r.sortDir === -1 ? r.sortDir : fallback.sortDir,
    watchSort: normalizeWatchSort(r.watchSort, fallback.watchSort),
    divBasis: isDivBasis(r.divBasis) ? r.divBasis : fallback.divBasis,
  };
}
