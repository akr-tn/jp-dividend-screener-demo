import type { Stock, StockDetailData } from "../types";

/** 詳細の項目が、一覧の Stock の中に入っている(分ける前の、古いデータ)か */
export const hasInlineDetail = (s: Stock): boolean => (s as Partial<StockDetailData>).price_history !== undefined;

/** 古いデータ(分ける前)で、Stock の中に入っている詳細の項目を、StockDetailData として取り出す */
export function inlineDetail(s: Stock): StockDetailData {
  const x = s as Stock & Partial<StockDetailData>;
  return {
    business: x.business, industry_en: x.industry_en, website: x.website, employees: x.employees, extras: x.extras,
    annual_dividends: x.annual_dividends ?? [], yield_history: x.yield_history ?? [], price_history: x.price_history ?? [],
    financials: x.financials ?? [], trends: x.trends, quarters: x.quarters, reasons: s.signal.reasons ?? [],
  };
}

const cache = new Map<string, Promise<StockDetailData>>();

/**
 * 銘柄の詳細(public/data/stock/<コード>.json)を読む。同じ銘柄は、1回だけ読む(一覧に戻って、また開いても、読み直さない)。
 * cache: "no-cache" は、毎回、更新の有無を確かめる(1日に数回、データが変わるため。変わっていなければ、本体は、再送されない)。
 * 失敗したときは、覚えない(次に開いたときに、やり直せる)
 */
export function loadStockDetail(code: string): Promise<StockDetailData> {
  let p = cache.get(code);
  if (!p) {
    p = fetch(`data/stock/${encodeURIComponent(code)}.json`, { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<StockDetailData>) : Promise.reject(new Error(String(r.status)))));
    p.catch(() => cache.delete(code));
    cache.set(code, p);
  }
  return p;
}

/** テスト用: 覚えている詳細を、すべて捨てる */
export const clearStockDetailCache = (): void => cache.clear();
