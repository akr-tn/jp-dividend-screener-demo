import type { Etf } from "../types";

export type EtfSortKey =
  | "symbol" | "name" | "price" | "yield" | "buyYield" | "expense" | "cagr" | "inc" | "nocut" | "ret1" | "ret3" | "aum";
export type EtfSortDir = 1 | -1;

export interface EtfFilters {
  query: string;
  /** "" = すべてのグループ */
  group: string;
  minYield: number;
  /** 現在の利回りが目安利回り以上のものだけ */
  onlyZone: boolean;
}

export interface EtfPrefs extends EtfFilters {
  sortKey: EtfSortKey;
  sortDir: EtfSortDir;
}

export const ETF_PREFS_KEY = "etf-prefs-v1";
export const defaultEtfPrefs: EtfPrefs = { query: "", group: "", minYield: 0, onlyZone: false, sortKey: "yield", sortDir: -1 };

type Value = number | string | null;
const accessors: Record<EtfSortKey, (e: Etf) => Value> = {
  symbol: (e) => e.symbol,
  name: (e) => e.name,
  price: (e) => e.metrics.price,
  yield: (e) => e.metrics.yield,
  buyYield: (e) => e.metrics.buy_yield,
  expense: (e) => e.metrics.expense_ratio,
  cagr: (e) => e.metrics.div_cagr_5y ?? e.metrics.div_cagr_3y,
  inc: (e) => e.metrics.increase_years,
  nocut: (e) => e.metrics.nocut_years,
  ret1: (e) => e.metrics.ret_1y,
  ret3: (e) => e.metrics.ret_3y,
  aum: (e) => e.metrics.aum,
};
export const etfSortKeys = Object.keys(accessors) as EtfSortKey[];
const isEtfSortKey = (k: unknown): k is EtfSortKey => typeof k === "string" && k in accessors;

/** 初めて押したときの並び順。コード・名称・経費率(低いほど良い)は昇順、それ以外は大きい順 */
export const defaultEtfDir = (k: EtfSortKey): EtfSortDir => (k === "symbol" || k === "name" || k === "expense" ? 1 : -1);

/** 現在の利回りが、目安利回り以上か(目安がなければ false) */
export const etfInZone = (e: Etf): boolean => (e.metrics.to_buy_pct ?? 1) <= 0;

export function filterEtfs(etfs: Etf[], f: EtfFilters): Etf[] {
  const needle = f.query.trim().toLowerCase();
  return etfs.filter(
    (e) =>
      (!needle || e.symbol.toLowerCase().includes(needle) || e.name.toLowerCase().includes(needle) || (e.name_en ?? "").toLowerCase().includes(needle)) &&
      (!f.group || e.group === f.group) &&
      (e.metrics.yield ?? 0) >= f.minYield &&
      (!f.onlyZone || etfInZone(e)),
  );
}

/** 値が取れていないETFは、昇順・降順のどちらでも最後。同じ値のときは、ティッカー順 */
export function sortEtfs(etfs: Etf[], key: EtfSortKey, dir: EtfSortDir): Etf[] {
  const get = accessors[key];
  return [...etfs].sort((a, b) => {
    const x = get(a), y = get(b);
    if (x == null || y == null) return x == null && y == null ? a.symbol.localeCompare(b.symbol) : x == null ? 1 : -1;
    return (x > y ? 1 : x < y ? -1 : 0) * dir || a.symbol.localeCompare(b.symbol);
  });
}

const num = (v: unknown, d: number) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? v : d);

/** 保存された値(信用できない)を検証して、EtfPrefs にする。形が合わない項目は初期値に戻す。 */
export function normalizeEtfPrefs(raw: unknown, fallback: EtfPrefs = defaultEtfPrefs): EtfPrefs {
  if (typeof raw !== "object" || raw === null) return fallback;
  const r = raw as Record<string, unknown>;
  return {
    query: typeof r.query === "string" ? r.query : fallback.query,
    group: typeof r.group === "string" ? r.group : fallback.group,
    minYield: num(r.minYield, fallback.minYield),
    onlyZone: typeof r.onlyZone === "boolean" ? r.onlyZone : fallback.onlyZone,
    sortKey: isEtfSortKey(r.sortKey) ? r.sortKey : fallback.sortKey,
    sortDir: r.sortDir === 1 || r.sortDir === -1 ? r.sortDir : fallback.sortDir,
  };
}
