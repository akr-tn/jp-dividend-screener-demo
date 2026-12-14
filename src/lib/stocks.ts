import type { Size, Stock, Style } from "../types";
import { passCount } from "./watch";

export type SortKey =
  | "fav" | "code" | "name" | "sector" | "size" | "style" | "price" | "yield" | "avg" | "yieldDev" | "cagr" | "roe"
  | "buyYield" | "toBuy" | "inc" | "nocut" | "payout" | "per" | "pbr" | "cap" | "score"
  | "valueScore" | "stability" | "growth"   // 3つの点数
  | "pass"   // チェックリスト(10項目)の○の数
  | "stock" | "buy";   // 複数の情報をまとめた列(銘柄=銘柄名、買い時=スコアで並べ替え)
export type SortDir = 1 | -1;

export interface Filters {
  query: string;
  minYield: number;
  minNocut: number;
  /** 最低時価総額(億円) */
  minCap: number;
  onlyBuy: boolean;
  onlyFav: boolean;
  /** 自分の保有銘柄(ポートフォリオで読み込んだCSV)だけ */
  onlyHeld: boolean;
  /** チェックリスト(10項目)で、○がこの数以上(0=絞り込まない) */
  minPass: number;
  /** 優良銘柄のみ */
  onlyQuality: boolean;
  /** "" = すべて */
  size: Size | "";
  style: Style | "";
  /** 利回りの背景: increase=増配(配当が増えた) / drop=株価の大幅下落 / ""=すべて(「両方」は、どちらにも含む) */
  cause: "" | "increase" | "drop";
}

export const defaultFilters: Filters = { query: "", minYield: 0, minNocut: 0, minCap: 0, minPass: 0, onlyBuy: false, onlyFav: false, onlyHeld: false, onlyQuality: false, size: "", style: "", cause: "" };

/** 並べ替え用の順序(大型→小型、ディフェンシブ→景気敏感) */
const SIZE_ORDER: Record<Size, number> = { 大型: 0, 中型: 1, 小型: 2 };
const STYLE_ORDER: Record<Style, number> = { ディフェンシブ: 0, 中間: 1, 景気敏感: 2 };

/** 3つの点数(割安度・安定性・成長性)の1つ。古いデータや、使える指標がなければnull */
export const groupScore = (s: Stock, key: "value" | "stability" | "growth"): number | null =>
  s.signal.groups?.find((g) => g.key === key)?.score ?? null;

type Value = number | string | null;
const accessors: Record<SortKey, (s: Stock, fav: boolean) => Value> = {
  fav: (_, fav) => (fav ? 1 : 0),
  code: (s) => s.code,
  name: (s) => s.name,
  sector: (s) => s.sector,
  size: (s) => (s.size ? SIZE_ORDER[s.size] : null),
  style: (s) => (s.style ? STYLE_ORDER[s.style] : null),
  price: (s) => s.metrics.price,
  yield: (s) => s.metrics.yield,
  avg: (s) => s.metrics.yield_avg,
  yieldDev: (s) => s.metrics.yield_dev,
  cagr: (s) => s.metrics.dividend_cagr,
  roe: (s) => s.metrics.roe,
  buyYield: (s) => s.metrics.buy_yield,
  toBuy: (s) => s.metrics.to_buy_pct,
  inc: (s) => s.metrics.increase_years,
  nocut: (s) => s.metrics.nocut_years,
  payout: (s) => s.metrics.payout,
  per: (s) => s.metrics.per,
  pbr: (s) => s.metrics.pbr,
  cap: (s) => s.metrics.market_cap,
  score: (s) => s.signal.score,
  valueScore: (s) => groupScore(s, "value"),
  stability: (s) => groupScore(s, "stability"),
  growth: (s) => groupScore(s, "growth"),
  pass: (s) => (s.checklist ? passCount(s) : null),
  stock: (s) => s.name,
  buy: (s) => s.signal.score,
};

/** 文字列の列と「買い時まで」(小さい=買い時に近い)は昇順、それ以外の数値の列は降順を初期の並び順にする */
export const defaultDir = (key: SortKey): SortDir =>
  key === "code" || key === "name" || key === "stock" || key === "sector" || key === "size" || key === "style" || key === "toBuy" ? 1 : -1;

/** 利回り偏差値が60以上(過去平均より1標準偏差以上高い)なら割安寄りとして強調する */
export const isHighDev = (s: Stock): boolean => (s.metrics.yield_dev ?? 0) >= 60;

/** 現在の利回りが買い時利回り以上(=買い時圏)か */
export const inBuyZone = (s: Stock): boolean => (s.metrics.to_buy_pct ?? 1) <= 0;

export function filterStocks(stocks: Stock[], f: Filters, favs: ReadonlySet<string>, held: ReadonlySet<string> = new Set()): Stock[] {
  const needle = f.query.trim().toLowerCase();
  return stocks.filter(
    (s) =>
      (!needle || (s.code + s.name).toLowerCase().includes(needle)) &&
      (s.metrics.yield ?? 0) >= f.minYield &&
      s.metrics.nocut_years >= f.minNocut &&
      (f.minCap <= 0 || (s.metrics.market_cap ?? 0) >= f.minCap * 1e8) &&
      (f.minPass <= 0 || passCount(s) >= f.minPass) &&
      (!f.onlyBuy || s.signal.label === "買い時") &&
      (!f.onlyFav || favs.has(s.code)) &&
      (!f.onlyHeld || held.has(s.code)) &&
      (!f.onlyQuality || s.quality) &&
      (!f.size || s.size === f.size) &&
      (!f.style || s.style === f.style) &&
      (!f.cause || s.metrics.yield_cause === f.cause || s.metrics.yield_cause === "both"),
  );
}

/** 値なし(null)は並び順に関係なく常に末尾 */
export function sortStocks(stocks: Stock[], key: SortKey, dir: SortDir, favs: ReadonlySet<string>): Stock[] {
  const get = accessors[key];
  return [...stocks].sort((a, b) => {
    const x = get(a, favs.has(a.code)), y = get(b, favs.has(b.code));
    if (x == null) return y == null ? 0 : 1;
    if (y == null) return -1;
    return (x > y ? 1 : x < y ? -1 : 0) * dir;
  });
}

/** 全銘柄の中で最も新しい株価の日付(YYYY-MM-DD)。なければ null */
export function latestPriceDate(stocks: Stock[]): string | null {
  let latest: string | null = null;
  for (const s of stocks) {
    const d = s.metrics.price_date;
    if (d && (latest === null || d > latest)) latest = d;
  }
  return latest;
}

/** 最新の日付より古い株価か(取引停止・取得の遅れなど)。表示で注意を促す */
export const isStalePrice = (s: Stock, latest: string | null): boolean =>
  latest !== null && s.metrics.price_date != null && s.metrics.price_date < latest;
