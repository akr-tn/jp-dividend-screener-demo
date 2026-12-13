import { describe, expect, it } from "vitest";
import type { Etf, Stock } from "../types";
import {
  buildJpPortfolio, buildUsPortfolio, defaultPortfolioPrefs, JP_TAX, MAX_AMOUNT, normalizePortfolioPrefs, pickDiversified,
  sizePortfolio, summarize, US_TAX_EFFECTIVE, type Portfolio,
} from "./portfolio";

let seq = 0;
function stock(o: { sector?: string; quality?: boolean; score?: number; stab?: number; yield?: number; nocut?: number; price?: number; warnings?: string[];
  label?: string; payout?: number | null; dropWeak?: boolean; size?: Stock["size"]; style?: Stock["style"]; turnover?: number | null } = {}): Stock {
  const code = String(1000 + seq++);
  return {
    code, name: "銘柄" + code, sector: o.sector ?? "業種" + code, size: o.size ?? "中型", style: o.style ?? "中間", quality: o.quality ?? false,
    metrics: { price: o.price ?? 1000, yield: o.yield ?? 3.5, ttm_dividend: ((o.price ?? 1000) * (o.yield ?? 3.5)) / 100, nocut_years: o.nocut ?? 12,
      increase_years: 5, payout: o.payout === undefined ? 40 : o.payout, drop_weak: o.dropWeak ?? false, avg_turnover: o.turnover === undefined ? 2e8 : o.turnover },
    signal: { score: o.score ?? 70, label: o.label ?? "検討", warnings: o.warnings ?? [],
      groups: [{ key: "stability", label: "安定性", score: o.stab ?? 70, available: 1 }] },
  } as unknown as Stock;
}

function etf(symbol: string, group: string, o: { yield?: number | null; vol?: number; nocut?: number; ret5?: number | null; dd?: number; aum?: number; exp?: number; price?: number } = {}): Etf {
  return {
    symbol, name: symbol + "ファンド", group,
    metrics: { price: o.price ?? 100, yield: o.yield === undefined ? 3 : o.yield, ttm_dividend: 3, volatility: o.vol ?? 12, nocut_years: o.nocut ?? 5, ret_5y: o.ret5 === undefined ? 8 : o.ret5,
      max_drawdown_5y: o.dd ?? -20, aum: o.aum ?? 1e10, expense_ratio: o.exp ?? 0.1, to_buy_pct: 5 },
  } as unknown as Etf;
}

describe("pickDiversified", () => {
  it("点数の高い順に、同じ業種は2銘柄までで選ぶ", () => {
    const xs = [{ s: "A", v: 9 }, { s: "A", v: 8 }, { s: "A", v: 7 }, { s: "B", v: 6 }, { s: "C", v: 5 }];
    expect(pickDiversified(xs, 4, (x) => x.v, (x) => x.s).map((x) => x.v)).toEqual([9, 8, 6, 5]);
    expect(pickDiversified(xs, 2, (x) => x.v, (x) => x.s).map((x) => x.v)).toEqual([9, 8]);
  });
});

describe("buildJpPortfolio", () => {
  it("安定重視は、優良で警告のない銘柄だけから選ぶ。比率は均等で、合計1", () => {
    const stocks = [
      ...Array.from({ length: 12 }, (_, i) => stock({ quality: true, stab: 80 - i })),
      stock({ quality: false, stab: 99, score: 99 }),                                  // 優良でない → 外す
      stock({ quality: true, stab: 99, warnings: ["直近3年以内に減配"] }),            // 警告あり → 外す
    ];
    const p = buildJpPortfolio(stocks, "stable");
    expect(p.holdings).toHaveLength(10);
    expect(p.holdings.every((h) => stocks.find((s) => s.code === h.id)!.quality)).toBe(true);
    expect(p.holdings.map((h) => h.weight)).toEqual(Array(10).fill(0.1));
    expect(p.holdings.reduce((a, h) => a + h.weight, 0)).toBeCloseTo(1, 10);
  });
  it("同じ業種は2銘柄まで。候補が足りないときは、銘柄数を減らして、補足を出す", () => {
    const stocks = Array.from({ length: 6 }, () => stock({ sector: "同じ業種", score: 80 }));
    const p = buildJpPortfolio(stocks, "balanced");
    expect(p.holdings).toHaveLength(2);
    expect(p.holdings[0].weight).toBe(0.5);
    expect(p.notes.join("")).toContain("2銘柄になりました");
  });
  it("バランスは、非減配10年未満・利回り3%未満・見送りを外し、総合点の高い順", () => {
    const stocks = [stock({ nocut: 9, score: 99 }), stock({ yield: 2.9, score: 98 }), stock({ label: "見送り", score: 97 }), stock({ score: 60 }), stock({ score: 75 })];
    expect(buildJpPortfolio(stocks, "balanced").holdings.map((h) => h.score)).toEqual([75, 60]);
  });
  it("高利回り重視は、利回り4%以上で、配当性向80%超・業績の弱い急落を外し、利回りの高い順", () => {
    const stocks = [stock({ yield: 8 }), stock({ yield: 7, payout: 95 }), stock({ yield: 6, dropWeak: true }), stock({ yield: 5 }), stock({ yield: 3.9 }), stock({ yield: 5.5, payout: null })];
    expect(buildJpPortfolio(stocks, "yield").holdings.map((h) => h.yield)).toEqual([8, 5.5, 5]);
  });
  it("売買代金が1億円未満の銘柄は外す(取れない銘柄は外さない)", () => {
    const stocks = [stock({ turnover: 5e7, score: 99 }), stock({ turnover: null, score: 80 })];
    expect(buildJpPortfolio(stocks, "balanced").holdings.map((h) => h.score)).toEqual([80]);
  });
});

describe("buildUsPortfolio", () => {
  const universe = [
    etf("VYM", "高配当", { nocut: 15, vol: 11 }), etf("HDV", "高配当", { ret5: 12 }), etf("SPHD", "高配当", { yield: 5 }),
    etf("TINY", "高配当", { yield: 9, ret5: 20, vol: 1, aum: 1e8 }),                       // 純資産が小さい → 外す
    etf("DGRO", "増配・配当成長", { vol: 10 }), etf("VIG", "増配・配当成長", { vol: 11 }), etf("SCHD", "増配・配当成長", { vol: 12 }),
    etf("BND", "債券・優先株", { vol: 4, yield: 4 }), etf("TLT", "債券・優先株", { vol: 10, yield: 4.8, dd: -50 }),
    etf("GLD", "金(ゴールド)", { yield: null, exp: 0.4, nocut: 0, dd: -35 }), etf("GLDM", "金(ゴールド)", { yield: null, exp: 0.1, nocut: 0, dd: -35 }),
  ];
  it("安定重視: 配分の合計が1。値動きの小さい順・金は経費率の低い順。純資産が小さいETFや、下落が大きい債券は外す", () => {
    const p = buildUsPortfolio(universe, "stable");
    const ids = p.holdings.map((h) => h.id);
    expect(ids).toEqual(expect.arrayContaining(["VYM", "DGRO", "VIG", "BND", "GLDM"]));
    expect(ids).not.toContain("TINY");
    expect(ids).not.toContain("TLT");
    expect(ids).not.toContain("GLD");
    expect(p.holdings.reduce((a, h) => a + h.weight, 0)).toBeCloseTo(1, 10);
    expect(p.holdings.find((h) => h.id === "DGRO")!.weight).toBeCloseTo(0.175, 10);   // 増配35%を2本で
  });
  it("バランスは、5年リターンの高い順。高利回り重視は、利回りの高い順(分配が減っていないもの)", () => {
    expect(buildUsPortfolio(universe, "balanced").holdings.find((h) => h.tag === "高配当")!.id).toBe("HDV");
    const y = buildUsPortfolio(universe, "yield");
    expect(y.holdings.find((h) => h.tag === "高配当")!.id).toBe("SPHD");
    expect(y.holdings.some((h) => h.id === "GLDM")).toBe(false);                       // 高利回り重視に、金はない
  });
  it("グループに、条件を満たすETFがないときは、除いて、比率を取り直す", () => {
    const p = buildUsPortfolio(universe.filter((e) => e.group !== "債券・優先株"), "stable");
    expect(p.notes.join("")).toContain("債券・優先株");
    expect(p.holdings.reduce((a, h) => a + h.weight, 0)).toBeCloseTo(1, 10);
  });
});

describe("sizePortfolio", () => {
  const mk = (...hs: { id: string; w: number; price: number; unit?: number; dps?: number; kind?: "stock" | "etf" }[]): Portfolio => ({
    notes: [],
    holdings: hs.map((h) => ({ kind: h.kind ?? "stock", id: h.id, name: h.id, tag: "t", weight: h.w, price: h.price, unit: h.unit ?? 100, yield: 3, dps: h.dps ?? 30, reasons: [] })),
  });
  it("目標の金額を超えない範囲で買い、端数は現金に残す。年間配当と税引後を出す", () => {
    const s = sizePortfolio(mk({ id: "A", w: 0.5, price: 1000, dps: 40 }, { id: "B", w: 0.5, price: 2500, dps: 60 }), 1_000_000, null);
    expect(s.items.map((i) => i.shares)).toEqual([500, 200]);
    expect(s.invested).toBe(1_000_000);
    expect(s.cash).toBe(0);
    expect(s.dividend).toBe(500 * 40 + 200 * 60);
    expect(s.dividendAfterTax).toBeCloseTo(s.dividend * (1 - JP_TAX), 6);
    expect(s.yieldOnCost).toBeCloseTo(3.2, 6);
  });
  it("100株単位で、目標に届かないときは、残りの現金で、目標との差が縮まるものから買い足す", () => {
    // 目標は各50万円。1単位は、Aが30万円、Bが35万円。まず1単位ずつ(30万+35万)で、現金が35万円残る。
    // Aをもう1単位買うと、目標との差が20万→10万に縮む(Bは、15万→20万に広がる)ので、Aだけ買い足す
    const s = sizePortfolio(mk({ id: "A", w: 0.5, price: 3000 }, { id: "B", w: 0.5, price: 3500 }), 1_000_000, null);
    expect(s.items.map((i) => i.shares)).toEqual([200, 100]);
    expect(s.invested).toBe(950_000);
    expect(s.cash).toBe(50_000);
    // 現金が足りなければ、買えない
    const t = sizePortfolio(mk({ id: "A", w: 1, price: 5000 }), 300_000, null);
    expect(t.items[0].shares).toBe(0);
    expect(t.cash).toBe(300_000);
    expect(t.yieldOnCost).toBeNull();
  });
  it("ETFは、為替(1ドル何円)で円にして、1口単位で買う。税は、日本株より重い", () => {
    const s = sizePortfolio(mk({ id: "VYM", w: 1, price: 100, unit: 1, dps: 3, kind: "etf" }), 1_000_000, 150);
    expect(s.items[0].shares).toBe(66);                 // 100ドル×150円=1.5万円。100万円÷1.5万円=66.6
    expect(s.items[0].priceYen).toBe(15000);
    expect(s.dividend).toBeCloseTo(66 * 3 * 150, 6);
    expect(s.dividendAfterTax).toBeCloseTo(s.dividend * (1 - US_TAX_EFFECTIVE), 6);
    expect(US_TAX_EFFECTIVE).toBeGreaterThan(JP_TAX);
    expect(sizePortfolio(mk({ id: "VYM", w: 1, price: 100, unit: 1, kind: "etf" }), 1_000_000, null).items[0].shares).toBe(0);   // 為替が取れないと、円にできない
  });
});

describe("summarize", () => {
  it("比率で加重した平均と、業種・規模・景気区分の比率を出す。値のない項目は、除いて取り直す", () => {
    const p = buildJpPortfolio([stock({ sector: "A", yield: 4, size: "大型", style: "ディフェンシブ", nocut: 10 }), stock({ sector: "B", yield: 3.2, nocut: 20, score: 80, quality: true })], "balanced");
    const s = summarize({ ...p, holdings: p.holdings.map((h, i) => ({ ...h, yield: i === 0 ? 4 : null })) });
    expect(s.avgYield).toBe(4);                                          // 値のある銘柄だけで取り直す
    expect(s.avgNocut).toBe(15);                                         // 非減配は、両方に値があるので、(10+20)÷2
    expect(s.byTag.map((x) => x.label).sort()).toEqual(["A", "B"].sort());
    expect(s.bySize.find((x) => x.label === "大型")!.weight).toBe(0.5);
    expect(s.byStyle.map((x) => x.label)).toEqual(expect.arrayContaining(["ディフェンシブ", "中間"]));
  });
});

describe("normalizePortfolioPrefs", () => {
  it("正しい値は残し、知らない値・不正な投資額は、初期値に戻す。投資額は上限に丸める", () => {
    expect(normalizePortfolioPrefs({ market: "us", type: "yield", amount: 5_000_000 })).toEqual({ market: "us", type: "yield", amount: 5_000_000 });
    expect(normalizePortfolioPrefs({ market: "zz", type: 1, amount: -5 })).toEqual(defaultPortfolioPrefs);
    expect(normalizePortfolioPrefs({ amount: 1e15 }).amount).toBe(MAX_AMOUNT);
    expect(normalizePortfolioPrefs(null)).toEqual(defaultPortfolioPrefs);
    expect(normalizePortfolioPrefs({ amount: "300" }).amount).toBe(defaultPortfolioPrefs.amount);
  });
});
