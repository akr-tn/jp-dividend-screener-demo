import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { daysToEarnings, daysToLastBuy, defaultDir, defaultFilters, filterStocks, groupScore, inBuyZone, isHighDev, isLongTerm, isStalePrice, latestPriceDate, reachPct, sortStocks, yieldInZone } from "./stocks";

function stock(code: string, name: string, over: { yield?: number | null; nocut?: number; score?: number; label?: Stock["signal"]["label"]; size?: Stock["size"]; style?: Stock["style"]; quality?: boolean } = {}): Stock {
  return {
    code, name, sector: null, size: over.size ?? null, size_basis: over.size ? "TOPIX" : null, style: over.style ?? null, quality: over.quality ?? false,
    policy: "", updated: "2026-01-01",
    metrics: {
      price: 1000, price_date: "2026-12-08", yield: over.yield === undefined ? 3 : over.yield, ttm_dividend: 30, yield_avg: 3, yield_years: 10,
      yield_percentile: 50, increase_years: 0, nocut_years: over.nocut ?? 0, ma200_dev: 0, dividend_cagr: null, annual_years: 8, fy_month: 12, earnings_stable: null, latest_loss: null,
      debt_to_equity: null, current_ratio: null, fcf: null, fcf_coverage: null, volatility: null, avg_turnover: null,
      per_vs_sector: null, pbr_vs_sector: null,
      yield_dev: null, yield_pct_3y: null, yield_pct_5y: null, per_vs_self: null, per_median: null, per_hist_n: 0, pbr_vs_self: null, pbr_median: null, pbr_hist_n: 0,
      price_pos: null, drawdown_3y: null, rsi14: null, buy_yield: null, buy_price: null, to_buy_pct: null, per: null, pbr: null,
      roe: null, payout: null, eps: null, op_margin: null, revenue_growth: null, earnings_growth: null, market_cap: null,
    },
    signal: { score: over.score ?? 50, label: over.label ?? "検討", raw_score: over.score ?? 50, reasons: [], categories: [], warnings: [], gate: { passed: true, favorable: [], available: [], need: 0 } },
  };
}

const none = new Set<string>();
const A = stock("1111", "アルファ", { yield: 4, nocut: 10, score: 80, label: "買い時" });
const B = stock("2222", "ベータ", { yield: 2, nocut: 3, score: 40, label: "様子見" });
const C = stock("3333", "ガンマ", { yield: null, nocut: 0, score: 60 });

describe("3つの点数(割安度・安定性・成長性)", () => {
  const withGroups = (st: Stock, v: number | null, sb: number | null, g: number | null): Stock => ({
    ...st, signal: { ...st.signal, groups: [
      { key: "value", label: "割安度", score: v, available: 1 }, { key: "stability", label: "安定性", score: sb, available: 1 },
      { key: "growth", label: "成長性", score: g, available: 1 }] } });
  it("groupScore は、点数を返す。古いデータ・指標なしは null", () => {
    expect(groupScore(withGroups(A, 80, 60, 40), "stability")).toBe(60);
    expect(groupScore(withGroups(A, 80, null, 40), "stability")).toBeNull();
    expect(groupScore(A, "growth")).toBeNull();
  });
  it("安定性・成長性・割安度で並べ替えられる。値なしは、いつも末尾", () => {
    const a = withGroups(A, 50, 90, 10), b = withGroups(B, 70, 60, 80), c = withGroups(C, null, null, null);
    expect(sortStocks([a, b, c], "stability", -1, none).map((s) => s.code)).toEqual(["1111", "2222", "3333"]);
    expect(sortStocks([a, b, c], "growth", -1, none).map((s) => s.code)).toEqual(["2222", "1111", "3333"]);
    expect(sortStocks([a, b, c], "valueScore", 1, none).map((s) => s.code)).toEqual(["1111", "2222", "3333"]);
  });
});

describe("filterStocks", () => {
  it("借金: 無借金のみ / 実質無借金以上。判定できない銘柄(金融業など)は、どちらでも出ない", () => {
    const withDebt = (st: Stock, d: Stock["metrics"]["debt_status"]): Stock => ({ ...st, metrics: { ...st.metrics, debt_status: d } });
    const free = withDebt(A, "無借金"), net = withDebt(B, "実質無借金"), has = withDebt(C, "有借金"), unknown = stock("4444", "デルタ", {});
    const all = [free, net, has, unknown];
    expect(filterStocks(all, { ...defaultFilters, debtFree: "free" }, none)).toEqual([free]);
    expect(filterStocks(all, { ...defaultFilters, debtFree: "net" }, none)).toEqual([free, net]);
    expect(filterStocks(all, defaultFilters, none)).toEqual(all);
  });
  it("検索はコードと銘柄名に効く", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, query: "ベータ" }, none)).toEqual([B]);
    expect(filterStocks([A, B, C], { ...defaultFilters, query: "1111" }, none)).toEqual([A]);
  });
  it("最低利回り・最低非減配・買い時のみ", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, minYield: 3 }, none)).toEqual([A]);
    expect(filterStocks([A, B, C], { ...defaultFilters, minNocut: 5 }, none)).toEqual([A]);
    expect(filterStocks([A, B, C], { ...defaultFilters, onlyBuy: true }, none)).toEqual([A]);
  });
  it("利回りの背景: 増配 / 株価の下落。両方の銘柄は、どちらにも含む", () => {
    const withCause = (st: Stock, c: "increase" | "drop" | "both" | null): Stock => ({ ...st, metrics: { ...st.metrics, yield_cause: c } });
    const inc = withCause(A, "increase"), drop = withCause(B, "drop"), both = withCause(C, "both"), none_ = { ...A, code: "4444" };
    expect(filterStocks([inc, drop, both, none_], { ...defaultFilters, cause: "increase" }, none)).toEqual([inc, both]);
    expect(filterStocks([inc, drop, both, none_], { ...defaultFilters, cause: "drop" }, none)).toEqual([drop, both]);
    expect(filterStocks([inc, drop, both, none_], defaultFilters, none)).toHaveLength(4);
  });
  it("最低時価総額(億円)。時価総額が不明な銘柄は、指定すると除く", () => {
    const withCap = (st: Stock, cap: number | null): Stock => ({ ...st, metrics: { ...st.metrics, market_cap: cap } });
    const big = withCap(A, 5e11), mid = withCap(B, 3e10), unknown = withCap(C, null);
    expect(filterStocks([big, mid, unknown], { ...defaultFilters, minCap: 300 }, none)).toEqual([big, mid]);   // 300億円以上(ちょうどは含む)
    expect(filterStocks([big, mid, unknown], { ...defaultFilters, minCap: 1000 }, none)).toEqual([big]);
    expect(filterStocks([big, mid, unknown], defaultFilters, none)).toHaveLength(3);                         // 0なら絞らない
  });
  it("保有のみ(保有銘柄のコードだけ。保有が空なら、何も出ない)", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, onlyHeld: true }, new Set(), new Set(["1111", "3333"]))).toEqual([A, C]);
    expect(filterStocks([A, B, C], { ...defaultFilters, onlyHeld: true }, new Set())).toEqual([]);
    expect(filterStocks([A, B, C], defaultFilters, new Set(), new Set(["1111"]))).toHaveLength(3);   // オフなら、絞らない
  });
  it("お気に入りのみ", () => {
    expect(filterStocks([A, B, C], { ...defaultFilters, onlyFav: true }, new Set(["2222"]))).toEqual([B]);
  });
});

describe("規模・景気区分", () => {
  const L = stock("4444", "大型ディフェ", { size: "大型", style: "ディフェンシブ" });
  const M = stock("5555", "中型敏感", { size: "中型", style: "景気敏感" });
  const S = stock("6666", "小型中間", { size: "小型", style: "中間" });
  const U = stock("7777", "区分なし");
  it("規模・景気区分で絞り込める(空はすべて)", () => {
    const all = [L, M, S, U];
    expect(filterStocks(all, { ...defaultFilters, size: "中型" }, none)).toEqual([M]);
    expect(filterStocks(all, { ...defaultFilters, style: "ディフェンシブ" }, none)).toEqual([L]);
    expect(filterStocks(all, { ...defaultFilters, size: "小型", style: "景気敏感" }, none)).toEqual([]);
    expect(filterStocks(all, defaultFilters, none)).toEqual(all);
  });
  it("規模は時価総額の大きい順(初期)。景気区分はディフェンシブ→景気敏感の順に並ぶ。値なしは末尾", () => {
    const cap = (st: Stock, c: number | null): Stock => ({ ...st, metrics: { ...st.metrics, market_cap: c } });
    const L1 = cap(L, 5e12), M1 = cap(M, 2e11), S1 = cap(S, 5e10), U1 = cap(U, null);
    expect(defaultDir("size")).toBe(-1);
    expect(sortStocks([S1, U1, L1, M1], "size", defaultDir("size"), none)).toEqual([L1, M1, S1, U1]);
    expect(sortStocks([M1, U1, L1, S1], "size", 1, none)).toEqual([S1, M1, L1, U1]);     // 小さい順にしても、値なしは末尾
    expect(sortStocks([M, U, S, L], "style", defaultDir("style"), none)).toEqual([L, S, M, U]);
  });
});

describe("sortStocks", () => {
  it("降順・昇順", () => {
    expect(sortStocks([B, A], "score", -1, none)).toEqual([A, B]);
    expect(sortStocks([A, B], "score", 1, none)).toEqual([B, A]);
  });
  it("値なしは並び順に関係なく末尾", () => {
    expect(sortStocks([C, A, B], "yield", -1, none).map((s) => s.code)).toEqual(["1111", "2222", "3333"]);
    expect(sortStocks([C, A, B], "yield", 1, none).map((s) => s.code)).toEqual(["2222", "1111", "3333"]);
  });
  it("元の配列は変更しない", () => {
    const src = [B, A];
    sortStocks(src, "score", -1, none);
    expect(src).toEqual([B, A]);
  });
});

describe("チェックリスト(10項目)", () => {
  const items = (oks: (boolean | null)[]) => oks.map((ok, i) => ({ n: i + 1, label: `項目${i + 1}`, ok, value: "-", note: "" }));
  const withChecklist = (base: Stock, oks: (boolean | null)[]): Stock => ({ ...base, checklist: items(oks) });
  const x = withChecklist(A, [true, true, true, true, true, true, true, false, null, null]);   // ○7
  const y = withChecklist(B, [true, false, false, false, null, null, null, null, null, null]);   // ○1
  it("○の数で、絞り込む(判定できない項目は数えない)", () => {
    expect(filterStocks([x, y], { ...defaultFilters, minPass: 5 }, none)).toEqual([x]);
    expect(filterStocks([x, y], { ...defaultFilters, minPass: 0 }, none)).toEqual([x, y]);
  });
  it("チェックリストのない銘柄は、絞り込むと外れ、並べ替えでは最後になる", () => {
    expect(filterStocks([x, A], { ...defaultFilters, minPass: 1 }, none)).toEqual([x]);
    expect(sortStocks([A, y, x], "pass", -1, none)).toEqual([x, y, A]);   // ○7 → ○1 → チェックなし
  });
});

describe("買い時ライン", () => {
  const withBuy = (code: string, to: number | null): Stock => {
    const s = stock(code, code);
    s.metrics.to_buy_pct = to;
    return s;
  };
  it("to_buy_pct が0以下、または既に達成していれば買い時圏", () => {
    expect(inBuyZone(withBuy("a", -3))).toBe(true);
    expect(inBuyZone(withBuy("b", 0))).toBe(true);
    expect(inBuyZone(withBuy("c", 5.2))).toBe(false);
    expect(inBuyZone(withBuy("d", null))).toBe(false);   // ライン未算出は買い時圏にしない
  });
  it("「買い時まで」は小さい順(近い順)が初期の並び", () => {
    expect(defaultDir("toBuy")).toBe(1);
    const rows = sortStocks([withBuy("far", 12), withBuy("zone", -4), withBuy("none", null), withBuy("near", 3)], "toBuy", 1, none);
    expect(rows.map((s) => s.code)).toEqual(["zone", "near", "far", "none"]);
  });
});

describe("株価の時点", () => {
  const at = (code: string, d: string | null): Stock => {
    const s = stock(code, code);
    s.metrics.price_date = d;
    return s;
  };
  it("最も新しい日付を返す(日付なしは無視)", () => {
    expect(latestPriceDate([at("a", "2026-12-05"), at("b", "2026-12-08"), at("c", null)])).toBe("2026-12-08");
    expect(latestPriceDate([at("a", null)])).toBeNull();
    expect(latestPriceDate([])).toBeNull();
  });
  it("最新より古い株価は注意表示の対象", () => {
    expect(isStalePrice(at("a", "2026-12-05"), "2026-12-08")).toBe(true);
    expect(isStalePrice(at("b", "2026-12-08"), "2026-12-08")).toBe(false);
    expect(isStalePrice(at("c", null), "2026-12-08")).toBe(false);
  });
});

describe("利回り偏差値", () => {
  const withDev = (code: string, dev: number | null) => {
    const s = stock(code, code);
    s.metrics.yield_dev = dev;
    return s;
  };
  it("60以上を割安寄りとして強調する", () => {
    expect(isHighDev(withDev("a", 60))).toBe(true);
    expect(isHighDev(withDev("b", 59.9))).toBe(false);
    expect(isHighDev(withDev("c", null))).toBe(false);
  });
  it("高い順が初期の並び。値なしは末尾", () => {
    const [a, b, c] = [withDev("a", 45), withDev("b", 72), withDev("c", null)];
    expect(sortStocks([a, c, b], "yieldDev", defaultDir("yieldDev"), none)).toEqual([b, a, c]);
  });
});

describe("優良銘柄", () => {
  const Q = stock("8001", "優良", { quality: true });
  const N = stock("8002", "通常");
  it("優良のみで絞り込める", () => {
    expect(filterStocks([Q, N], { ...defaultFilters, onlyQuality: true }, none)).toEqual([Q]);
    expect(filterStocks([Q, N], defaultFilters, none)).toEqual([Q, N]);
  });
  it("増配率・ROEで並べ替えられる(値なしは末尾)", () => {
    const a = stock("a", "a"), b = stock("b", "b"), c = stock("c", "c");
    a.metrics.dividend_cagr = 3; b.metrics.dividend_cagr = 9; c.metrics.dividend_cagr = null;
    expect(sortStocks([a, c, b], "cagr", defaultDir("cagr"), none)).toEqual([b, a, c]);
    a.metrics.roe = 5; b.metrics.roe = 2;
    expect(sortStocks([b, a], "roe", defaultDir("roe"), none)).toEqual([a, b]);
  });
});

describe("到達率・市場・決算月・決算日", () => {
  const withM = (st: Stock, m: Partial<Stock["metrics"]>, over: Partial<Stock> = {}): Stock => ({ ...st, ...over, metrics: { ...st.metrics, ...m } });
  const today = new Date(2026, 11, 14);   // 2026-12-14
  it("到達率=現在の利回り÷目安利回り。どちらかが無ければ null", () => {
    expect(reachPct(withM(A, { yield: 4, buy_yield: 5 }))).toBeCloseTo(80);
    expect(reachPct(withM(A, { yield: 5.5, buy_yield: 5 }))).toBeCloseTo(110);
    expect(reachPct(withM(A, { yield: null, buy_yield: 5 }))).toBeNull();
    expect(reachPct(withM(A, { yield: 4, buy_yield: null }))).toBeNull();
    expect(reachPct(withM(A, { yield: 4, buy_yield: 0 }))).toBeNull();
  });
  it("到達率で並べ替え(高い順が初期)。値なしは末尾", () => {
    const a = withM(A, { yield: 4, buy_yield: 5 }), b = withM(B, { yield: 6, buy_yield: 5 }), c = withM(C, { yield: 3, buy_yield: null });
    expect(defaultDir("reach")).toBe(-1);
    expect(sortStocks([a, b, c], "reach", -1, none).map((s) => s.code)).toEqual(["2222", "1111", "3333"]);
    expect(sortStocks([a, b, c], "reach", 1, none).map((s) => s.code)).toEqual(["1111", "2222", "3333"]);
  });
  it("PER・PBRは、低い順が初期", () => {
    expect(defaultDir("per")).toBe(1);
    expect(defaultDir("pbr")).toBe(1);
    expect(defaultDir("payout")).toBe(-1);
  });
  it("市場で絞る。市場が分からない銘柄は、市場を選ぶと出ない", () => {
    const p = { ...A, market: "プライム" as const }, g = { ...B, market: "グロース" as const }, u = C;
    expect(filterStocks([p, g, u], { ...defaultFilters, market: "プライム" }, none)).toEqual([p]);
    expect(filterStocks([p, g, u], { ...defaultFilters, market: "グロース" }, none)).toEqual([g]);
    expect(filterStocks([p, g, u], defaultFilters, none)).toHaveLength(3);
  });
  it("業種で絞る(空なら絞らない)。業種が分からない銘柄は、業種を選ぶと出ない", () => {
    const bank = { ...A, sector: "銀行業" }, food = { ...B, sector: "食料品" }, u = { ...C, sector: null };
    expect(filterStocks([bank, food, u], { ...defaultFilters, sector: "銀行業" }, none)).toEqual([bank]);
    expect(filterStocks([bank, food, u], { ...defaultFilters, sector: "食料品" }, none)).toEqual([food]);
    expect(filterStocks([bank, food, u], { ...defaultFilters, sector: "鉱業" }, none)).toEqual([]);
    expect(filterStocks([bank, food, u], defaultFilters, none)).toHaveLength(3);
  });
  it("決算月で絞る(0なら絞らない)", () => {
    const m3 = withM(A, { fy_month: 3 }), m12 = withM(B, { fy_month: 12 });
    expect(filterStocks([m3, m12], { ...defaultFilters, fyMonth: 3 }, none)).toEqual([m3]);
    expect(filterStocks([m3, m12], { ...defaultFilters, fyMonth: 0 }, none)).toHaveLength(2);
  });
  it("決算日までの日数。今日=0。過去・なし・読めない日付は null", () => {
    expect(daysToEarnings({ ...A, earnings_date: "2026-12-14" }, today)).toBe(0);
    expect(daysToEarnings({ ...A, earnings_date: "2026-12-24" }, today)).toBe(10);
    expect(daysToEarnings({ ...A, earnings_date: "2027-01-13" }, today)).toBe(30);
    expect(daysToEarnings({ ...A, earnings_date: "2026-12-13" }, today)).toBeNull();
    expect(daysToEarnings({ ...A, earnings_date: null }, today)).toBeNull();
    expect(daysToEarnings(A, today)).toBeNull();
    expect(daysToEarnings({ ...A, earnings_date: "12/24" }, today)).toBeNull();
  });
  it("利回りの緑: 実績は、実績の利回りが目安以上。予想は、予想の利回りが目安以上(予想が実績と大きく違う銘柄は、緑にしない)", () => {
    const x = withM(A, { yield: 3, buy_yield: 4, to_buy_pct: 33, fwd_yield: 4.5, fwd_warn: false });   // 実績は目安未満・予想は目安以上
    expect(yieldInZone(x, "actual")).toBe(false);
    expect(yieldInZone(x, "forecast")).toBe(true);
    const y = withM(A, { yield: 5, buy_yield: 4, to_buy_pct: -20, fwd_yield: 3.5, fwd_warn: false });  // 実績は目安以上・予想は目安未満
    expect(yieldInZone(y, "actual")).toBe(true);
    expect(yieldInZone(y, "forecast")).toBe(false);
    expect(yieldInZone(withM(A, { buy_yield: 4, fwd_yield: 4, fwd_warn: false }), "forecast")).toBe(true);   // ちょうど目安は、緑
    expect(yieldInZone(withM(A, { buy_yield: 4, fwd_yield: 9, fwd_warn: true }), "forecast")).toBe(false);    // 予想がずれている疑い
    expect(yieldInZone(withM(A, { buy_yield: null, fwd_yield: 9, fwd_warn: false }), "forecast")).toBe(false); // 目安がない
    expect(yieldInZone(withM(A, { buy_yield: 4, fwd_yield: null, fwd_warn: false }), "forecast")).toBe(false); // 予想がない
  });
  it("権利付き最終日までの日数。権利落ち日の前営業日で、今日=0。期限を過ぎた・なし・読めない日付は null", () => {
    // 今日=2026-12-14(月)。権利落ち日 2026-12-16(水) → 期限は 12-15(火)=あと1日
    expect(daysToLastBuy({ ...A, ex_div_date: "2026-12-16" }, today)).toBe(1);
    expect(daysToLastBuy({ ...A, ex_div_date: "2026-12-15" }, today)).toBe(0);     // 権利落ち日が明日 → 期限は今日(大引けまで)
    expect(daysToLastBuy({ ...A, ex_div_date: "2026-12-14" }, today)).toBeNull();  // 権利落ち日が今日 → 期限は昨日で、過ぎている
    expect(daysToLastBuy({ ...A, ex_div_date: "2027-01-04" }, today)).toBe(16);    // 大発会 → 期限は 12-30(休業日をはさむ)
    expect(daysToLastBuy({ ...A, ex_div_date: null }, today)).toBeNull();
    expect(daysToLastBuy(A, today)).toBeNull();
    expect(daysToLastBuy({ ...A, ex_div_date: "12/16" }, today)).toBeNull();
  });
  it("権利付き最終日の並び替えは、期限が近い順で、権利落ち日がない銘柄は末尾", () => {
    expect(defaultDir("lastBuy")).toBe(1);
    const ahead = (n: number) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
    const near = { ...A, ex_div_date: ahead(20) }, far = { ...B, ex_div_date: ahead(120) };
    expect(sortStocks([far, C, near], "lastBuy", 1, none).map((s) => s.code)).toEqual(["1111", "2222", "3333"]);
  });
  it("決算発表が近い銘柄だけに絞る(予定が分からない銘柄は出ない)", () => {
    const a = { ...A, earnings_date: "2026-12-20" }, b = { ...B, earnings_date: "2027-02-04" }, c = C;
    expect(filterStocks([a, b, c], { ...defaultFilters, earnDays: 14 }, none, none, today)).toEqual([a]);
    expect(filterStocks([a, b, c], { ...defaultFilters, earnDays: 90 }, none, none, today)).toEqual([a, b]);
    expect(filterStocks([a, b, c], defaultFilters, none, none, today)).toHaveLength(3);
  });
});

describe("長期保有向き(実績が長い王道)", () => {
  const mk = (nocut: number, inc: number, capOku: number | null): Stock =>
    ({ code: "x", name: "x", metrics: { nocut_years: nocut, increase_years: inc, market_cap: capOku == null ? null : capOku * 1e8 } } as unknown as Stock);
  it("非減配15年以上・連続増配10年以上・時価総額1000億円以上の、3つがそろうと付く(利回りは問わない)", () => {
    expect(isLongTerm(mk(25, 25, 80000))).toBe(true);        // 花王のような、利回りの低い王道
    expect(isLongTerm(mk(15, 10, 1000))).toBe(true);         // 境目は含む
    expect(isLongTerm(mk(14, 25, 80000))).toBe(false);       // 非減配が足りない
    expect(isLongTerm(mk(25, 9, 80000))).toBe(false);        // 増配が足りない
    expect(isLongTerm(mk(25, 25, 999))).toBe(false);         // 小さい
    expect(isLongTerm(mk(25, 25, null))).toBe(false);        // 時価総額が不明
  });
  it("「長期保有向きのみ」で絞り込める", () => {
    const xs = [mk(25, 25, 5000), mk(5, 5, 5000)];
    expect(filterStocks(xs, { ...defaultFilters, onlyLongTerm: true }, new Set())).toHaveLength(1);
    expect(filterStocks(xs, defaultFilters, new Set())).toHaveLength(2);
  });
});


describe("減配リスク(列・絞り込み)", () => {
  const risk = (code: string, level: "低" | "中" | "高" | null, pts: number): Stock => ({ ...stock(code, `銘柄${code}`, {}), cut_risk: { level, pts, checks: level ? 6 : 1 } } as Stock);
  const lo = risk("1", "低", 0), mid = risk("2", "中", 3), hi = risk("3", "高", 6), na = risk("4", null, 0), none_ = stock("5", "古いデータ", {});
  it("減配リスクの列は、危険の点の小さい順(安全が先)が初期。判定不可・データなしは、いつも末尾", () => {
    expect(defaultDir("cutrisk")).toBe(1);
    expect(sortStocks([hi, na, lo, none_, mid], "cutrisk", 1, none).map((s) => s.code)).toEqual(["1", "2", "3", "4", "5"]);
    expect(sortStocks([hi, na, lo, none_, mid], "cutrisk", -1, none).map((s) => s.code).slice(0, 3)).toEqual(["3", "2", "1"]);
  });
  it("「減配リスク高を除く」は、高だけを除く(中・低・判定不可・データなしは残る)", () => {
    const all = [lo, mid, hi, na, none_];
    expect(filterStocks(all, { ...defaultFilters, noHighRisk: true }, none).map((s) => s.code)).toEqual(["1", "2", "4", "5"]);
    expect(filterStocks(all, defaultFilters, none)).toHaveLength(5);
  });
});
