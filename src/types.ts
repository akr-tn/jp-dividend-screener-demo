export type Label = "買い時" | "検討" | "様子見";

export interface Metrics {
  price: number | null;
  yield: number | null;
  ttm_dividend: number;
  yield_avg5: number | null;
  yield_percentile: number | null;
  increase_years: number;
  nocut_years: number;
  ma200_dev: number | null;
  per: number | null;
  pbr: number | null;
  roe: number | null;
  payout: number | null;
  eps: number | null;
  op_margin: number | null;
  revenue_growth: number | null;
  earnings_growth: number | null;
  market_cap: number | null;
  high52?: number;
  low52?: number;
}

export interface Reason { ok: boolean; text: string }
export interface Signal { score: number; label: Label; reasons: Reason[] }
export interface AnnualDividend { year: number; dividend: number }
export interface Financial {
  year: number;
  revenue: number | null;
  op_income: number | null;
  net_income: number | null;
  eps: number | null;
}
/** [日付(YYYY-MM-DD), 値] */
export type Point = [string, number];

export interface Stock {
  code: string;
  name: string;
  sector: string | null;
  policy: string;
  metrics: Metrics;
  signal: Signal;
  annual_dividends: AnnualDividend[];
  yield_history: Point[];
  price_history: Point[];
  financials: Financial[];
  updated: string;
}

export interface Dataset {
  generated: string;
  sample: boolean;
  failed: string[];
  stocks: Stock[];
}
