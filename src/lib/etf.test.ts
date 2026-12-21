import { describe, expect, it } from "vitest";
import type { Etf, EtfMetrics } from "../types";
import { defaultEtfDir, defaultEtfPrefs, etfBuy, etfInZone, etfYield, filterEtfs, fxLevel, makeMoney, noDividends, normalizeEtfPrefs, sortEtfs, VIX_LEVELS, vixLevel } from "./etf";

const mk = (symbol: string, group: string, m: Partial<EtfMetrics>, name = symbol): Etf => ({
  symbol, name, name_en: `${symbol} Fund`, group, category: null, family: null, currency: "USD", inception: null,
  history_start: "2015-01-01", history_years: 11, description: null,
  metrics: { price: 100, price_date: "2026-12-10", ttm_dividend: null, yield: null, yield_yahoo: null, yield_avg: null, yield_years: null, yield_dev: null,
    buy_yield: null, buy_price: null, to_buy_pct: null, div_cagr_3y: null, div_cagr_5y: null, div_chg_last: null, increase_years: 0, nocut_years: 0,
    payments_12m: 4, ret_1y: null, ret_3y: null, ret_5y: null, price_ret_1y: null, volatility: null, drawdown_3y: null, max_drawdown_5y: null,
    price_pos: null, expense_ratio: null, aum: null, nav: null, avg_turnover: null, beta: null, stock_pct: null, turnover_ratio: null, ...m },
  yield_history: [], price_history: [], annual_dividends: [], jpy: null, top_holdings: [], sectors: [],
});

const A = mk("VYM", "高配当", { yield: 2.3, expense_ratio: 0.04, to_buy_pct: 12, div_cagr_5y: 4 }, "バンガード・米国高配当株式ETF");
const B = mk("SPYD", "高配当", { yield: 4.2, expense_ratio: 0.07, to_buy_pct: -3 });
const C = mk("SCHD", "増配・配当成長", { yield: 3.0, expense_ratio: 0.06, div_cagr_3y: 9, increase_years: 12 });
const D = mk("NEW", "高配当", {});     // 履歴が短く、指標が取れていない
const all = [A, B, C, D];
const syms = (xs: Etf[]) => xs.map((e) => e.symbol);

describe("ETFの絞り込み", () => {
  it("ティッカー・日本語名・英語名で探せる(大文字小文字は問わない)", () => {
    expect(syms(filterEtfs(all, { ...defaultEtfPrefs, query: "vym" }))).toEqual(["VYM"]);
    expect(syms(filterEtfs(all, { ...defaultEtfPrefs, query: "高配当株式" }))).toEqual(["VYM"]);
    expect(syms(filterEtfs(all, { ...defaultEtfPrefs, query: "schd fund" }))).toEqual(["SCHD"]);
  });
  it("グループ・最低利回り・目安以上だけ", () => {
    expect(syms(filterEtfs(all, { ...defaultEtfPrefs, group: "増配・配当成長" }))).toEqual(["SCHD"]);
    expect(syms(filterEtfs(all, { ...defaultEtfPrefs, minYield: 3 }))).toEqual(["SPYD", "SCHD"]);   // 利回りが取れないETFは、0扱いで外れる
    expect(syms(filterEtfs(all, { ...defaultEtfPrefs, onlyZone: true }))).toEqual(["SPYD"]);
    expect(etfInZone(B)).toBe(true);
    expect(etfInZone(A)).toBe(false);
    expect(etfInZone(D)).toBe(false);          // 目安がないものは、目安以上とは言わない
  });
});

describe("ETFの並べ替え", () => {
  it("利回りは大きい順(初期)。取れていないETFは、昇順・降順のどちらでも最後", () => {
    expect(syms(sortEtfs(all, "yield", -1))).toEqual(["SPYD", "SCHD", "VYM", "NEW"]);
    expect(syms(sortEtfs(all, "yield", 1))).toEqual(["VYM", "SCHD", "SPYD", "NEW"]);
  });
  it("経費率は低い順が初めの並び。配当の成長は、5年がなければ3年で比べる", () => {
    expect(defaultEtfDir("expense")).toBe(1);
    expect(defaultEtfDir("symbol")).toBe(1);
    expect(defaultEtfDir("yield")).toBe(-1);
    expect(syms(sortEtfs(all, "expense", 1))).toEqual(["VYM", "SCHD", "SPYD", "NEW"]);
    expect(syms(sortEtfs(all, "cagr", -1))).toEqual(["SCHD", "VYM", "NEW", "SPYD"]);       // SCHD 9(3年)> VYM 4(5年)。取れない2つは、ティッカー順
  });
  it("同じ値は、ティッカー順。元の配列は、書き換えない", () => {
    const before = syms(all);
    expect(syms(sortEtfs([B, A, D, C], "inc", -1))).toEqual(["SCHD", "NEW", "SPYD", "VYM"]);
    expect(syms(all)).toEqual(before);
  });
});

describe("normalizeEtfPrefs", () => {
  it("使える値は残し、使えない値は初期値に戻す", () => {
    expect(normalizeEtfPrefs({ query: "x", group: "REIT", minYield: 3, onlyZone: true, sortKey: "expense", sortDir: 1 }))
      .toEqual({ query: "x", group: "REIT", minYield: 3, onlyZone: true, sortKey: "expense", sortDir: 1, ccy: "usd" });
    expect(normalizeEtfPrefs({ ccy: "jpy" }).ccy).toBe("jpy");
    expect(normalizeEtfPrefs({ ccy: "eur" }).ccy).toBe("usd");
    expect(normalizeEtfPrefs(null)).toBe(defaultEtfPrefs);
    expect(normalizeEtfPrefs({ query: 3, group: null, minYield: -1, onlyZone: "yes", sortKey: "gone", sortDir: 5 })).toEqual(defaultEtfPrefs);
  });
});

describe("makeMoney(ドル・円の表示)", () => {
  const fx = { pair: "USDJPY", date: "2026-12-08", rate: 150 };
  it("円のときは、最新の為替で換算する", () => {
    const m = makeMoney({ fx }, "jpy");
    expect(m.ccy).toBe("jpy");
    expect(m.price(100)).toBe("¥15,000");
    expect(m.big(1e11)).toBe("15.0兆円");       // 1000億ドル × 150円
    expect(m.price(null)).toBe("-");
  });
  it("ドルのとき、または為替が取れていないときは、ドルのまま", () => {
    expect(makeMoney({ fx }, "usd").price(100)).toBe("$100.00");
    expect(makeMoney({ fx: null }, "jpy").ccy).toBe("usd");
    expect(makeMoney(null, "jpy").price(100)).toBe("$100.00");
  });
});

describe("ETFの買い時フラグ", () => {
  it("目安以上で、分配が減っていなければ buy。減っていれば check。目安未満・目安なし・分配金なしは null", () => {
    expect(etfBuy(mk("A", "g", { yield: 4, to_buy_pct: -3, nocut_years: 5 }))).toBe("buy");
    expect(etfBuy(mk("B", "g", { yield: 4, to_buy_pct: 0, nocut_years: 1 }))).toBe("buy");        // ちょうど目安は、目安以上
    expect(etfBuy(mk("C", "g", { yield: 4, to_buy_pct: -3, nocut_years: 0 }))).toBe("check");
    expect(etfBuy(mk("D", "g", { yield: 2, to_buy_pct: 10, nocut_years: 8 }))).toBeNull();
    expect(etfBuy(mk("E", "g", { yield: null, to_buy_pct: null }))).toBeNull();
    expect(etfBuy(mk("GLD", "金", { yield: null, to_buy_pct: -1, payments_12m: 0 }))).toBeNull();
  });
});

describe("為替の水準(fxLevel)", () => {
  const fx = (percentile?: number) => ({ pair: "USDJPY", date: "2026-12-11", rate: 160, ...(percentile == null ? {} : { percentile }) });
  it("円安の高値圏(上位20%)・円高の水準(下位20%)・中間に分ける。ちょうど境目は、極端な側", () => {
    expect(fxLevel(fx(97))).toMatchObject({ tone: "weak", label: "円安の高値圏", top: 3 });
    expect(fxLevel(fx(80))?.tone).toBe("weak");
    expect(fxLevel(fx(79))?.tone).toBe("mid");
    expect(fxLevel(fx(21))?.tone).toBe("mid");
    expect(fxLevel(fx(20))).toMatchObject({ tone: "strong", label: "円高の水準" });
  });
  it("期間中でいちばんの円安でも、順位は1%以上。水準のデータがなければ null(古いデータ)", () => {
    expect(fxLevel(fx(100))?.top).toBe(1);
    expect(fxLevel(fx())).toBeNull();
    expect(fxLevel(null)).toBeNull();
  });
});

describe("noDividends(金などの、分配金なし)", () => {
  it("分配金の履歴も、直近12か月の分配もなければ true", () => {
    expect(noDividends(mk("GLD", "金", { payments_12m: 0 }))).toBe(true);
    expect(noDividends(mk("VYM", "高配当", { payments_12m: 4 }))).toBe(false);
    expect({ ...mk("X", "g", { payments_12m: 0 }), annual_dividends: [{ year: 2024, dividend: 1 }] }).toSatisfy((e) => !noDividends(e));
  });
  it("利回りの目安以上のみ・最低利回りの絞り込みでは、外れる(利回りがないため)", () => {
    const all = [mk("GLD", "金", { yield: null, to_buy_pct: null, payments_12m: 0 }), mk("VYM", "高配当", { yield: 3, to_buy_pct: -1 })];
    expect(filterEtfs(all, { ...defaultEtfPrefs, onlyZone: true }).map((e) => e.symbol)).toEqual(["VYM"]);
    expect(filterEtfs(all, { ...defaultEtfPrefs }).map((e) => e.symbol)).toEqual(["GLD", "VYM"]);
  });
});

describe("VIXの水準(vixLevel)", () => {
  it("15未満・20未満・30未満・40未満・40以上で分ける。境目は上の区分に入る", () => {
    expect(vixLevel({ value: 12.3 })).toMatchObject({ tone: "calm", label: "平穏" });
    expect(vixLevel({ value: 15 })).toMatchObject({ tone: "mid", label: "平常" });
    expect(vixLevel({ value: 19.99 })).toMatchObject({ tone: "mid" });
    expect(vixLevel({ value: 20 })).toMatchObject({ tone: "warn", label: "警戒" });
    expect(vixLevel({ value: 29.9 })).toMatchObject({ tone: "warn" });
    expect(vixLevel({ value: 30 })).toMatchObject({ tone: "fear", label: "強い警戒" });
    expect(vixLevel({ value: 39.9 })).toMatchObject({ tone: "fear" });
    expect(vixLevel({ value: 40 })).toMatchObject({ tone: "panic", label: "パニック" });
    expect(vixLevel({ value: 82.7 })).toMatchObject({ tone: "panic" });
  });
  it("区分の表は、小さい順に並び、最初は0から始まる(判定の取りこぼしがない)", () => {
    expect(VIX_LEVELS[0].from).toBe(0);
    expect(VIX_LEVELS.map((l) => l.from)).toEqual([0, 15, 20, 30, 40]);
    expect(VIX_LEVELS.every((l) => l.history.length > 0 && l.range.length > 0 && l.move.length > 0)).toBe(true);
  });
  it("VIXがなければ null(画面に出さない)", () => {
    expect(vixLevel(null)).toBeNull();
    expect(vixLevel(undefined)).toBeNull();
  });
});

describe("J-REITの並べ替え(時価総額・PBR)", () => {
  const a = mk("A", "住宅", { market_cap: 3e11, pbr: 1.5 }), b = mk("B", "物流・産業", { market_cap: 1e11, pbr: 0.9 }), c = mk("C", "住宅", { market_cap: null, pbr: null });
  it("時価総額は、大きい順。取れていないものは、最後", () => {
    expect(sortEtfs([c, b, a], "mcap", -1).map((e) => e.symbol)).toEqual(["A", "B", "C"]);
    expect(sortEtfs([c, b, a], "mcap", 1).map((e) => e.symbol)).toEqual(["B", "A", "C"]);   // 昇順でも、取れていないものは最後
  });
  it("PBRは、低い順が初期(低いほど割安)。取れていないものは、最後", () => {
    expect(defaultEtfDir("pbr")).toBe(1);
    expect(defaultEtfDir("mcap")).toBe(-1);
    expect(sortEtfs([c, a, b], "pbr", defaultEtfDir("pbr")).map((e) => e.symbol)).toEqual(["B", "A", "C"]);
  });
  it("グループ(住宅など)で絞り込める", () => {
    expect(filterEtfs([a, b, c], { ...defaultEtfPrefs, group: "住宅" }).map((e) => e.symbol)).toEqual(["A", "C"]);
  });
});

describe("円建ての利回り", () => {
  const e = (sym: string, usd: number, price: number, ttmJpy: number | null): Etf =>
    ({ symbol: sym, name: sym, group: "g", metrics: { yield: usd, price, buy_yield: 4 }, jpy: ttmJpy == null ? null : { ttm_dividend: ttmJpy } } as unknown as Etf);
  it("円を選ぶと、円に換算した分配金 ÷ 円に換算した株価。ドルのままなら、ドル建ての値", () => {
    const a = e("A", 3.0, 100, 440);          // 年3ドル。分配を受け取った日の為替の平均が146.7円
    expect(etfYield(a)).toBe(3.0);
    expect(etfYield(a, "usd", 160)).toBe(3.0);
    expect(etfYield(a, "jpy", 160)).toBeCloseTo((440 / (100 * 160)) * 100, 6);     // 2.75%。円安が進んだ分だけ、低い
  });
  it("円建ての分配金が取れていなければ、ドル建てのまま", () => {
    expect(etfYield(e("B", 3.0, 100, null), "jpy", 160)).toBe(3.0);
    expect(etfYield(e("C", 3.0, 100, 440), "jpy", 0)).toBe(3.0);
  });
  it("並べ替えと「最低利回り」の絞り込みも、円を選んだときは、円建ての利回りで行う", () => {
    const x = e("X", 3.2, 100, 480 * 0.9), y = e("Y", 3.0, 100, 480);     // ドルは X が高いが、円建ては Y が高い
    expect(sortEtfs([x, y], "yield", -1).map((t) => t.symbol)).toEqual(["X", "Y"]);
    expect(sortEtfs([x, y], "yield", -1, "jpy", 160).map((t) => t.symbol)).toEqual(["Y", "X"]);
    expect(filterEtfs([x, y], { ...defaultEtfPrefs, minYield: 3 }).map((t) => t.symbol)).toEqual(["X", "Y"]);
    expect(filterEtfs([x, y], { ...defaultEtfPrefs, minYield: 3 }, "jpy", 160).map((t) => t.symbol)).toEqual(["Y"]);
  });
});
