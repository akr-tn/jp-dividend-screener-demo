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
  /** 52週レンジ内の位置(0=安値, 100=高値) */
  pos52?: number;
  /** 配当の年平均成長率(%)。期間不足ならnull */
  dividend_cagr: number | null;
  annual_years: number;
  /** 純利益が全年黒字か。データ不足ならnull */
  earnings_stable: boolean | null;
  latest_loss: boolean | null;
}

export type CategoryKey = "valuation" | "stability" | "growth" | "quality" | "timing";
export interface Reason { ok: boolean; text: string; category: CategoryKey }
export interface CategoryScore { key: CategoryKey; label: string; score: number; max: number }
export interface Signal {
  /** 警告があれば上限(69)が掛かった後の値 */
  score: number;
  label: Label;
  /** 上限を掛ける前の素点 */
  raw_score: number;
  reasons: Reason[];
  categories: CategoryScore[];
  /** 危険信号。1つでもあれば「買い時」にならない */
  warnings: string[];
}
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
