import { describe, expect, it } from "vitest";
import type { Etf, EtfDataset, ReitDataset, Stock } from "../types";
import type { RawHolding } from "./holdingsCsv";
import { buildPositions, defaultHoldDir, filterPositions, heldCodes, holdingKey, JP_TAX, removeHolding, sortPositions, summarize, US_TAX_EFFECTIVE, yieldBands, type Position } from "./holdings";

const stock = (code: string, o: Partial<Stock> & { price?: number; ttm?: number; sector?: string } = {}): Stock => ({
  code, name: `銘柄${code}`, sector: o.sector ?? "輸送用機器", size: o.size ?? "大型", style: o.style ?? "景気敏感", quality: o.quality ?? false,
  metrics: { price: o.price ?? 3000, ttm_dividend: o.ttm ?? 120, yield: ((o.ttm ?? 120) / (o.price ?? 3000)) * 100 },
  signal: { label: o.signal?.label ?? "検討", score: 60, warnings: [] },
} as unknown as Stock);

const etf = (symbol: string, price: number, ttm: number | null): Etf =>
  ({ symbol, name: `${symbol} ファンド`, group: "高配当", metrics: { price, ttm_dividend: ttm } } as unknown as Etf);
const ds = (etfs: Etf[], rate: number | null = 150): EtfDataset => ({ etfs, fx: rate == null ? null : { rate } } as unknown as EtfDataset);

const reit = (symbol: string, group: string, price: number, ttm: number): Etf =>
  ({ symbol, name: `${symbol} 投資法人`, group, metrics: { price, ttm_dividend: ttm } } as unknown as Etf);
const rds = (reits: Etf[]): ReitDataset => ({ reits } as unknown as ReitDataset);

const jp = (code: string, qty: number, cost: number | null, price: number | null, value: number | null, name = `銘柄${code}`): RawHolding =>
  ({ section: "jp", code, name, qty, cost, price, value });

describe("配当の基準(予想)での年間配当", () => {
  const fwdStock = (code: string, ttm: number, fwd: number | null): Stock => {
    const st = stock(code, { ttm });
    (st.metrics as { fwd_dps?: number | null }).fwd_dps = fwd;
    return st;
  };
  it("予想のとき、日本株は、予想の配当×株数。予想がない銘柄は、実績で代わりにして、印を付ける", () => {
    const stocks = [fwdStock("1111", 100, 130), fwdStock("2222", 100, null)];
    const ps = buildPositions([jp("1111", 10, null, 3000, 30000), jp("2222", 10, null, 3000, 30000)], stocks, null, null, "forecast");
    expect(ps.find((p) => p.stock?.code === "1111")).toMatchObject({ dividend: 1300 });
    expect(ps.find((p) => p.stock?.code === "1111")?.usedActual).toBeUndefined();
    expect(ps.find((p) => p.stock?.code === "2222")).toMatchObject({ dividend: 1000, usedActual: true });
  });
  it("実績(初期値)のとき、これまでと同じ(実績×株数)", () => {
    const [p] = buildPositions([jp("1111", 10, null, 3000, 30000)], [fwdStock("1111", 100, 130)], null);
    expect(p.dividend).toBe(1000);
    expect(p.usedActual).toBeUndefined();
  });
  it("米国ETF・J-REITは、予想を持たないので、予想の基準でも、実績のまま(代用の印も付けない)", () => {
    const [e] = buildPositions([{ section: "us", code: "VYM", name: "VYM", qty: 10, cost: null, price: null, value: null }], [], ds([etf("VYM", 125, 3.2)], 150), null, "forecast");
    expect(e.dividend).toBeCloseTo(10 * 3.2 * 150);
    expect(e.usedActual).toBeUndefined();
  });
});

describe("保有とデータの結びつけ(buildPositions)", () => {
  const stocks = [stock("7203", { price: 3000, ttm: 120 }), stock("1928", { price: 3240, ttm: 144 })];

  it("日本株: 評価額はCSVの金額、配当はデータの直近12か月×株数、利回りは評価額・取得額のそれぞれで", () => {
    const [p] = buildPositions([jp("7203", 100, 2500, 2800, 280000)], stocks, null);
    expect(p).toMatchObject({ kind: "stock", name: "銘柄7203", value: 280000, cost: 2500, costTotal: 250000, dividend: 12000, group: "輸送用機器" });
    expect(p.yieldNow).toBeCloseTo((12000 / 280000) * 100, 6);
    expect(p.yieldCost).toBeCloseTo((12000 / 250000) * 100, 6);
    expect(p.dividendAfterTax).toBeCloseTo(12000 * (1 - JP_TAX), 6);
  });
  it("同じ銘柄の複数の口座は、1つにまとめる(取得単価は数量で加重)", () => {
    const [p] = buildPositions([jp("7203", 100, 2500, 2800, 280000), jp("7203", 300, 2900, 2800, 840000)], stocks, null);
    expect(p).toMatchObject({ qty: 400, accounts: 2, value: 1120000, cost: 2800 });
  });
  it("取得単価が、一部の口座で分からないときは、取得単価を出さない", () => {
    const [p] = buildPositions([jp("7203", 100, 2500, 2800, 280000), jp("7203", 100, null, 2800, 280000)], stocks, null);
    expect(p.cost).toBeNull();
    expect(p.yieldCost).toBeNull();
    expect(p.yieldNow).not.toBeNull();
  });
  it("CSVに評価額がなければ、数量×現在値(それもなければ、データの株価)", () => {
    expect(buildPositions([jp("7203", 100, null, 2800, null)], stocks, null)[0].value).toBe(280000);
    expect(buildPositions([jp("7203", 100, null, null, null)], stocks, null)[0].value).toBe(300000);
  });
  it("データにない日本株は、評価額だけ(配当は計算しない)", () => {
    const [p] = buildPositions([jp("9999", 100, 100, 120, 12000)], stocks, null);
    expect(p).toMatchObject({ kind: "stock", dividend: null, value: 12000, yieldNow: null });
    expect(p.note).toContain("データにない");
  });
  it("コードがない行は、その他", () => {
    const [p] = buildPositions([{ section: "jp", code: null, name: "謎の銘柄", qty: 1, cost: null, price: null, value: 5000 }], stocks, null);
    expect(p).toMatchObject({ kind: "other", value: 5000 });
  });
  it("投資信託: 評価額だけ。取得単価は使わない", () => {
    const [p] = buildPositions([{ section: "fund", code: null, name: "S&P500のファンド", qty: 1000000, cost: 15000, price: 18000, value: 2000000 }], stocks, null);
    expect(p).toMatchObject({ kind: "fund", group: "投資信託", value: 2000000, cost: null, dividend: null });
  });
  it("米国ETF: 株価・配当は、ドルを為替で円に直す。取得単価は、ドルとして円に直す。税は米国の分も", () => {
    const raw: RawHolding = { section: "us", code: "VYM", name: "VYM", qty: 10, cost: 100, price: 120, value: 1200 };
    const [p] = buildPositions([raw], stocks, ds([etf("VYM", 125, 3.2)], 150));
    expect(p).toMatchObject({ kind: "etf", group: "高配当", price: 18750, value: 187500, cost: 15000, costTotal: 150000 });
    expect(p.dividend).toBeCloseTo(10 * 3.2 * 150, 6);
    expect(p.dividendAfterTax).toBeCloseTo(4800 * (1 - US_TAX_EFFECTIVE), 6);
    expect(p.yieldNow).toBeCloseTo((4800 / 187500) * 100, 6);
  });
  it("米国の個別株(kind: stock)は「米国株」として、業種ごとに数える。ETFは「米国ETF」のまま", () => {
    const raw = { section: "us" as const, code: "KO", name: "KO", qty: 10, cost: 60, price: null, value: null };
    const ko = { ...etf("KO", 70, 1.9), kind: "stock", sector: "生活必需品", group: "個別株(定番の高配当・増配)" } as unknown as Etf;
    const [p] = buildPositions([raw], stocks, ds([ko, etf("VYM", 125, 3.2)], 150));
    expect(p).toMatchObject({ kind: "ustock", group: "生活必需品", price: 10500, value: 105000, cost: 9000 });
    expect(p.dividend).toBeCloseTo(10 * 1.9 * 150);
    expect(p.dividendAfterTax).toBeCloseTo(10 * 1.9 * 150 * (1 - US_TAX_EFFECTIVE));
  });

  it("米国で、為替がないときと、アプリにないティッカーは、円に直さない", () => {
    const raw: RawHolding = { section: "us", code: "VYM", name: "VYM", qty: 10, cost: 100, price: 120, value: 1200 };
    expect(buildPositions([raw], stocks, ds([etf("VYM", 125, 3.2)], null))[0]).toMatchObject({ kind: "other", value: null });
    expect(buildPositions([{ ...raw, code: "AAPL", name: "AAPL" }], stocks, ds([etf("VYM", 125, 3.2)]))[0]).toMatchObject({ kind: "other", value: null });
    expect(buildPositions([raw], stocks, null)[0].value).toBeNull();   // ETFのデータを、まだ読み込んでいない
  });
  it("評価額の大きい順に並べる(評価額が出ないものは最後)", () => {
    const ps = buildPositions([jp("1928", 1, null, null, 10), jp("7203", 1, null, null, 999), { section: "jp", code: null, name: "x", qty: 1, cost: null, price: null, value: null }], stocks, null);
    expect(ps.map((p) => p.code ?? p.name)).toEqual(["7203", "1928", "x"]);
  });
});

describe("銘柄の削除(removeHolding)", () => {
  const raws = [jp("7203", 100, null, null, 1), jp("1928", 100, null, null, 1), jp("7203", 50, null, null, 1),
    { section: "fund", code: null, name: "投信", qty: 1, cost: null, price: null, value: 1 } as RawHolding];
  it("同じ銘柄は、口座違いも、まとめて取り除く", () => {
    expect(removeHolding(raws, "jp:7203").map((h) => h.code ?? h.name)).toEqual(["1928", "投信"]);
  });
  it("コードのない銘柄は、名前で見分ける。区分が違えば、別の銘柄", () => {
    expect(removeHolding(raws, "fund:投信")).toHaveLength(3);
    expect(removeHolding(raws, "us:7203")).toHaveLength(4);
  });
  it("buildPositions の key と、同じ見分け方", () => {
    const [p] = buildPositions([raws[0]], [], null);
    expect(p.key).toBe(holdingKey(raws[0]));
  });
});

describe("全体の集計(summarize)", () => {
  const stocks = [stock("7203", { ttm: 120, price: 3000, sector: "輸送用機器", size: "大型", style: "景気敏感" }),
    stock("1928", { ttm: 144, price: 3240, sector: "建設業", size: "大型", style: "中間", quality: true, signal: { label: "買い時" } as Stock["signal"] })];
  const raws = [jp("7203", 100, 2500, 2800, 280000), jp("1928", 200, 3000, 3240, 648000),
    { section: "fund", code: null, name: "投信", qty: 1, cost: null, price: null, value: 1000000 } as RawHolding];
  const sm = summarize(buildPositions(raws, stocks, null));

  it("利回りの分布: 評価額の比率を、利回りの帯ごとに出す(利回りが出せない銘柄は「データなし」)", () => {
    const now = sm.byYield.now;
    expect(now.map((b) => b.label)).toEqual(["1%未満", "1〜2%", "2〜3%", "3〜4%", "4〜5%", "5%以上", "データなし"]);
    const w = (bs: typeof now, l: string) => bs.find((b) => b.label === l)!;
    expect(w(now, "4〜5%")).toMatchObject({ weight: 280000 + 648000, count: 2 });   // 4.29%と4.44%
    expect(w(now, "データなし")).toMatchObject({ weight: 1000000, count: 1, names: ["投信"] });
    expect(w(sm.byYield.cost, "4〜5%").count).toBe(2);                              // 取得利回りは 4.8% と 4.8%
    expect(now.reduce((a, b) => a + b.weight, 0)).toBe(sm.value);                  // 全部の評価額が、どこかの帯に入る
  });
  it("yieldBands: 帯の境目は、下限を含み、上限を含まない。評価額のない銘柄は数えない", () => {
    const mk = (name: string, value: number | null, y: number | null) => ({ name, value, yieldNow: y } as unknown as Position);
    const bs = yieldBands([mk("a", 100, 1), mk("b", 100, 0.99), mk("c", 100, 5), mk("d", null, 3), mk("e", 100, 0)], (p) => p.yieldNow);
    expect(bs.map((b) => b.count)).toEqual([2, 1, 0, 0, 0, 1, 0]);   // 0.99と0は「1%未満」、1は「1〜2%」、5は「5%以上」
  });
  it("評価額・損益・配当・利回り", () => {
    expect(sm.value).toBe(1928000);
    expect(sm.dividend).toBeCloseTo(12000 + 28800, 6);
    expect(sm.yieldNow).toBeCloseTo((40800 / 928000) * 100, 6);   // 配当のデータがある銘柄(日本株2つ)の評価額に対する割合。投信は含めない
    expect(sm.yieldCost).toBeCloseTo((40800 / (250000 + 600000)) * 100, 6);
    expect(sm.pnl).toBeCloseTo(280000 + 648000 - 850000, 6);
    expect(sm.coverage).toBeCloseTo(928000 / 1928000, 6);
  });
  it("比率は、評価額で。区分ごとにまとめる", () => {
    expect(sm.byAsset.map((s) => s.label)).toEqual(["投資信託", "日本株"]);
    expect(sm.byGroup.map((s) => s.label)).toEqual(["投資信託", "建設業", "輸送用機器"]);
    expect(sm.bySize).toEqual([{ label: "大型", weight: 928000 }]);       // 投信には、規模がない
    expect(sm.byTier.map((s) => s.label)).toEqual(["厳選", "注目"]);        // 買い時かつ優良=厳選
  });
  it("銘柄の比率は、日本株・米国・投資信託で、分ける", () => {
    expect(sm.byPosition.jp.map((s) => [s.label, s.weight])).toEqual([["銘柄1928", 648000], ["銘柄7203", 280000]]);
    expect(sm.byPosition.fund).toEqual([{ label: "投信", weight: 1000000 }]);
    expect(sm.byPosition.us).toEqual([]);
  });
  it("空の保有でも、落ちない", () => {
    expect(summarize([])).toMatchObject({ count: 0, value: 0, yieldNow: null, pnl: null, coverage: 0, byPosition: { jp: [], us: [], fund: [] } });
  });
});

describe("配当を、日本株と米国で分ける(summarize の byMarket)", () => {
  const stocks = [stock("7203", { ttm: 120, price: 3000 })];
  const raws: RawHolding[] = [
    jp("7203", 100, 2500, 2800, 280000),
    { section: "us", code: "VYM", name: "VYM", qty: 10, cost: 100, price: 120, value: 1200 },
    { section: "us", code: "AAPL", name: "AAPL", qty: 5, cost: 150, price: 190, value: 950 },          // アプリにない米国株は、配当を計算しない
    { section: "fund", code: null, name: "投信", qty: 1, cost: null, price: null, value: 1000000 },     // 投資信託も、含めない
  ];
  const sm = summarize(buildPositions(raws, stocks, ds([etf("VYM", 125, 3.2)], 150)));

  it("日本株: 配当・税引後・利回り", () => {
    expect(sm.byMarket.jp).toMatchObject({ count: 1, value: 280000, dividend: 12000 });
    expect(sm.byMarket.jp.dividendAfterTax).toBeCloseTo(12000 * (1 - JP_TAX), 6);
    expect(sm.byMarket.jp.yieldNow).toBeCloseTo((12000 / 280000) * 100, 6);
    expect(sm.byMarket.jp.yieldCost).toBeCloseTo((12000 / 250000) * 100, 6);
  });
  it("米国: 円に直した配当と、米国の税を引いた額(アプリにない米国株は含めない)", () => {
    expect(sm.byMarket.us).toMatchObject({ count: 1, value: 187500, dividend: 4800 });
    expect(sm.byMarket.us.dividendAfterTax).toBeCloseTo(4800 * (1 - US_TAX_EFFECTIVE), 6);
    expect(sm.byMarket.us.yieldNow).toBeCloseTo((4800 / 187500) * 100, 6);
  });
  it("日本と米国の合計が、全体の配当になる", () => {
    expect(sm.byMarket.jp.dividend + sm.byMarket.us.dividend).toBeCloseTo(sm.dividend, 6);
    expect(sm.byMarket.jp.dividendAfterTax + sm.byMarket.us.dividendAfterTax).toBeCloseTo(sm.dividendAfterTax, 6);
  });
  it("片方がなければ、0と null", () => {
    expect(summarize(buildPositions([raws[0]], stocks, null)).byMarket.us).toEqual({ count: 0, value: 0, dividend: 0, dividendAfterTax: 0, yieldNow: null, yieldCost: null });
  });
});

describe("保有している日本株のコード(heldCodes)", () => {
  const h = (section: RawHolding["section"], code: string | null, name: string): RawHolding => ({ section, code, name, qty: 100, cost: 1000, price: 1100, value: 110000 });
  it("日本株のコードだけを集める(米国・投信・コードなしは入れない)", () => {
    const set = heldCodes([h("jp", "8593", "三菱HCキャピタル"), h("jp", "285A", "キオクシア"), h("us", "VYM", "VYM"), h("fund", null, "投信"), h("jp", null, "コードなし")]);
    expect([...set].sort()).toEqual(["285A", "8593"]);
  });
  it("未読み込み(undefined)や空なら、空", () => {
    expect(heldCodes(undefined).size).toBe(0);
    expect(heldCodes([]).size).toBe(0);
  });
});

describe("J-REITの保有(日本株のデータにないコードは、J-REITのデータで結びつける)", () => {
  const stocks = [stock("7203")];
  it("評価額はCSVの金額、分配金はデータの直近12か月×口数、税は日本株と同じ", () => {
    const [p] = buildPositions([jp("8951", 10, 140000, 150000, 1500000, "日本ビルファンド")], stocks, null, rds([reit("8951", "オフィス", 148000, 7000)]));
    expect(p).toMatchObject({ kind: "reit", name: "8951 投資法人", group: "オフィス", value: 1500000, cost: 140000, costTotal: 1400000, dividend: 70000 });
    expect(p.dividendAfterTax).toBeCloseTo(70000 * (1 - JP_TAX), 6);
    expect(p.yieldNow).toBeCloseTo((70000 / 1500000) * 100, 6);
    expect(p.reit?.symbol).toBe("8951");
  });
  it("日本株のデータにあるコードは、日本株として扱う(J-REITのデータより先)", () => {
    const [p] = buildPositions([jp("7203", 1, null, 3000, 3000)], stocks, null, rds([reit("7203", "オフィス", 1, 1)]));
    expect(p.kind).toBe("stock");
  });
  it("どちらにもないコードや、J-REITのデータが未読み込みのときは、配当を計算しない(従来どおり)", () => {
    const [a] = buildPositions([jp("9999", 1, null, 100, 100)], stocks, null, rds([]));
    const [b] = buildPositions([jp("8951", 1, null, 100, 100)], stocks, null, null);
    expect(a).toMatchObject({ kind: "stock", dividend: null });
    expect(b).toMatchObject({ kind: "stock", dividend: null });
  });
  it("集計: 資産の種類に「Jリート」が出て、配当は、日本株の側に入る", () => {
    const ps = buildPositions([jp("7203", 100, null, 3000, 300000), jp("8951", 10, null, 150000, 1500000)], stocks, null, rds([reit("8951", "オフィス", 148000, 7000)]));
    const sum = summarize(ps);
    expect(sum.byAsset.map((x) => x.label)).toEqual(["Jリート", "日本株"]);
    expect(sum.byMarket.jp.dividend).toBe(100 * 120 + 70000);
  });
});

describe("日本株・米国株・投資信託の切り替え(filterPositions)", () => {
  const stocks = [stock("7203", { price: 3000, ttm: 120 })];
  const raw: RawHolding[] = [jp("7203", 100, null, 3000, 300000), { section: "us", code: "VYM", name: "VYM", qty: 10, cost: 100, price: 120, value: 1200 },
    { section: "fund", code: null, name: "投信A", qty: 10000, cost: null, price: null, value: 500000 }];
  const ps = buildPositions(raw, stocks, ds([etf("VYM", 125, 3.2)], 150));
  it("すべては、そのまま。種類を選ぶと、その種類の銘柄だけ", () => {
    expect(filterPositions(ps, "all")).toHaveLength(3);
    expect(filterPositions(ps, "jp").map((p) => p.code)).toEqual(["7203"]);
    expect(filterPositions(ps, "us").map((p) => p.code)).toEqual(["VYM"]);
    expect(filterPositions(ps, "fund").map((p) => p.name)).toEqual(["投信A"]);
  });
  it("選んだ種類だけで集計すると、評価額・配当・比率が、その種類だけになる", () => {
    const us = summarize(filterPositions(ps, "us"));
    expect(us.value).toBe(187500);
    expect(us.byMarket.jp.dividend).toBe(0);
    expect(us.byAsset.map((x) => x.label)).toEqual(["米国ETF"]);
    expect(summarize(filterPositions(ps, "fund")).dividend).toBe(0);
  });
});

describe("保有の一覧の並べ替え(sortPositions)", () => {
  const P = (name: string, o: Partial<Position>): Position =>
    ({ key: name, section: "jp", code: null, name, kind: "stock", qty: 1, cost: null, costTotal: null, price: null, value: null, dividend: null, dividendAfterTax: null,
       yieldNow: null, yieldCost: null, group: "", size: null, style: null, tier: null, accounts: 1, note: null, ...o } as Position);
  const rows = [
    P("あ", { value: 100, yieldNow: 3, yieldCost: 5, dividend: 10, tier: "注目" }),
    P("い", { value: 300, yieldNow: 4, yieldCost: null, dividend: 30, tier: "厳選" }),
    P("う", { value: 200, yieldNow: null, yieldCost: 2, dividend: null, tier: null }),
    P("え", { value: 200, yieldNow: 4, yieldCost: 9, dividend: 20, tier: "様子見" }),
  ];
  const names = (key: Parameters<typeof sortPositions>[1], dir: 1 | -1) => sortPositions(rows, key, dir).map((p) => p.name).join("");

  it("評価額: 大きい順・小さい順。同じ値のときは、名前順", () => {
    expect(names("value", -1)).toBe("いうえあ");
    expect(names("value", 1)).toBe("あうえい");
  });
  it("数字の列: 値のない銘柄は、昇順でも降順でも、最後", () => {
    expect(names("yieldNow", -1)).toBe("いえあう");
    expect(names("yieldNow", 1)).toBe("あいえう");
    expect(names("yieldCost", -1)).toBe("えあうい");
    expect(names("dividend", 1)).toBe("あえいう");
  });
  it("判定は、厳選が先。判定のない銘柄は、最後", () => {
    expect(names("tier", -1)).toBe("いあえう");
    expect(names("tier", 1)).toBe("えあいう");
  });
  it("銘柄名は、五十音順(逆順も)で、もとの配列は変えない", () => {
    const copy = [...rows];
    expect(names("name", 1)).toBe("あいうえ");
    expect(names("name", -1)).toBe("えういあ");
    expect(rows).toEqual(copy);
  });
  it("初めに押したときの向き: 名前は昇順、数字は降順", () => {
    expect(defaultHoldDir("name")).toBe(1);
    for (const k of ["value", "yieldNow", "yieldCost", "dividend", "tier"] as const) expect(defaultHoldDir(k)).toBe(-1);
  });
});
