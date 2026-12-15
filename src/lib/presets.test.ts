import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { normalizePrefs, type ListPrefs } from "./prefs";
import { PRESETS, PRESET_IDS, isPresetId, presetConditions, presetCounts, presetMatches, presetOf } from "./presets";
import { changedFilterCount, defaultFilters, filterStocks, type SortKey } from "./stocks";

/** 条件ぎりぎりで満たす銘柄(各プリセットの条件を、すべて満たす)。テストごとに、一部を書き換えて、外れることを確かめる */
function base(over: Partial<Stock["metrics"]> & { quality?: boolean } = {}): Stock {
  const { quality, ...m } = over;
  return {
    code: "1111", name: "テスト", sector: null, size: null, size_basis: null, style: null, quality: quality ?? true, policy: "", updated: "2026-01-01",
    metrics: {
      price: 1000, price_date: "2026-12-08", yield: 4.5, ttm_dividend: 45, yield_avg: 3, yield_years: 10, yield_percentile: 50, increase_years: 10, nocut_years: 10,
      ma200_dev: 0, dividend_cagr: 10, annual_years: 10, fy_month: 12, earnings_stable: true, latest_loss: false, debt_to_equity: 30, current_ratio: 1.5, fcf: 100,
      fcf_coverage: 2, volatility: null, avg_turnover: null, per_vs_sector: null, pbr_vs_sector: null, yield_dev: 55, yield_pct_3y: null, yield_pct_5y: null,
      per_vs_self: null, per_median: null, per_hist_n: 0, pbr_vs_self: null, pbr_median: null, pbr_hist_n: 0, price_pos: null, drawdown_3y: null, rsi14: null,
      buy_yield: null, buy_price: null, to_buy_pct: null, per: 10, pbr: 1.2, roe: 10, payout: 50, eps: 100, op_margin: 10, revenue_growth: 5, earnings_growth: 5,
      market_cap: 1e11, equity_ratio: 50, eps_cagr: 8, ...m,
    },
    signal: { score: 50, label: "検討", raw_score: 50, reasons: [], categories: [], warnings: [], gate: { passed: true, favorable: [], available: [], need: 0 } },
  } as unknown as Stock;
}

describe("ワンクリックの絞り込み(プリセット)", () => {
  it("5つあり、IDが重ならない。条件の文は、ルールの名前をつないだもの", () => {
    expect(PRESETS).toHaveLength(5);
    expect(new Set(PRESET_IDS).size).toBe(5);
    expect(presetConditions(presetOf("highLow"))).toBe("利回り4.5%以上・配当性向50%以下・非減配10年以上");
  });
  it("条件ぎりぎりの銘柄は、5つのプリセットすべてに当てはまる", () => {
    for (const id of PRESET_IDS) expect(presetMatches(id, base()), id).toBe(true);
  });
  it("連続増配重視: 連続増配が10年未満・配当性向が60%超・取れない場合は、外れる", () => {
    expect(presetMatches("increase", base({ increase_years: 9 }))).toBe(false);
    expect(presetMatches("increase", base({ payout: 61 }))).toBe(false);
    expect(presetMatches("increase", base({ payout: 60 }))).toBe(true);
    expect(presetMatches("increase", base({ payout: null }))).toBe(false);
    expect(presetMatches("increase", base({ payout: 0 }))).toBe(false);   // 0%は無配や取り違えの疑いがあるので、除く
  });
  it("高利回り×低配当性向: 利回り4.5%未満・配当性向50%超は、外れる", () => {
    expect(presetMatches("highLow", base({ yield: 4.4 }))).toBe(false);
    expect(presetMatches("highLow", base({ payout: 51 }))).toBe(false);
    expect(presetMatches("highLow", base({ yield: null }))).toBe(false);
  });
  it("財務堅実: 自己資本比率・流動比率・FCF・赤字のどれか1つでも外れると、外れる。取れなければ外れる", () => {
    expect(presetMatches("solid", base({ equity_ratio: 49.9 }))).toBe(false);
    expect(presetMatches("solid", base({ current_ratio: 1.4 }))).toBe(false);
    expect(presetMatches("solid", base({ fcf: 0 }))).toBe(false);
    expect(presetMatches("solid", base({ latest_loss: true }))).toBe(false);
    expect(presetMatches("solid", base({ equity_ratio: null }))).toBe(false);
    expect(presetMatches("solid", base({ latest_loss: null }))).toBe(true);   // 赤字かどうか不明は、赤字でない扱い(ほかの条件で絞る)
  });
  it("増配成長: 配当・EPSの成長率が足りない、または取れないと、外れる", () => {
    expect(presetMatches("growth", base({ dividend_cagr: 9.9 }))).toBe(false);
    expect(presetMatches("growth", base({ eps_cagr: 7.9 }))).toBe(false);
    expect(presetMatches("growth", base({ eps_cagr: null }))).toBe(false);
  });
  it("割安×優良: 優良でない・PBRが高い・偏差値が足りないと、外れる", () => {
    expect(presetMatches("valueQuality", base({ quality: false }))).toBe(false);
    expect(presetMatches("valueQuality", base({ pbr: 1.3 }))).toBe(false);
    expect(presetMatches("valueQuality", base({ yield_dev: 54 }))).toBe(false);
    expect(presetMatches("valueQuality", base({ pbr: null }))).toBe(false);
  });
  it("filterStocks は、プリセットで絞り、ほかの絞り込みと組み合わせられる", () => {
    const a = base(), b = { ...base({ payout: 70 }), code: "2222", name: "ベータ" }, c = { ...base({ yield: 6 }), code: "3333", name: "ガンマ" };
    const none = new Set<string>();
    expect(filterStocks([a, b, c], { ...defaultFilters, preset: "increase" }, none).map((s) => s.code)).toEqual(["1111", "3333"]);
    expect(filterStocks([a, b, c], { ...defaultFilters, preset: "increase", minYield: 5 }, none).map((s) => s.code)).toEqual(["3333"]);
    expect(filterStocks([a, b, c], defaultFilters, none)).toHaveLength(3);
  });
  it("数は、いまの絞り込みに関係なく、対象の銘柄で数える", () => {
    const a = base(), b = base({ payout: 70, quality: false });
    const n = presetCounts([a, b]);
    expect(n.increase).toBe(1);
    expect(n.valueQuality).toBe(1);
    expect(n.solid).toBe(2);
  });
  it("プリセットを選ぶと、変更中の絞り込みに数えられ、リセットで戻る", () => {
    expect(changedFilterCount(defaultFilters)).toBe(0);
    expect(changedFilterCount({ ...defaultFilters, preset: "solid" })).toBe(1);
  });
  it("保存された設定の、正しくないプリセットは、使わない(空に戻す)", () => {
    const fallback = { view: "all", layout: "simple", filters: defaultFilters, sortKey: "buy", sortDir: -1, watchSort: { key: "name", dir: 1 } } as unknown as ListPrefs;
    const isKey = (_k: string): _k is SortKey => true;
    expect(normalizePrefs({ filters: { preset: "solid" } }, fallback, isKey).filters.preset).toBe("solid");
    expect(normalizePrefs({ filters: { preset: "unknown" } }, fallback, isKey).filters.preset).toBe("");
    expect(normalizePrefs({ filters: {} }, fallback, isKey).filters.preset).toBe("");
    expect(isPresetId("increase")).toBe(true);
    expect(isPresetId("x")).toBe(false);
  });
});
