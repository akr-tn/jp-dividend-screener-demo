import { dividendPerShare, type DivBasis } from "./dividend";
import type { Etf, EtfDataset, ReitDataset, Size, Stock, Style } from "../types";
import type { RawHolding, Section } from "./holdingsCsv";
import type { Share } from "./pie";
import { tierOf, type Tier } from "./wording";

/** 国内の配当にかかる税(所得税・住民税・復興特別所得税) */
export const JP_TAX = 0.20315;
/** 米国ETFの分配金。米国で10%引かれたあと、日本の税がかかるとした、実効の税率の目安 */
export const US_TAX_EFFECTIVE = 1 - (1 - 0.10) * (1 - JP_TAX);

export type PosKind = "stock" | "reit" | "etf" | "ustock" | "fund" | "other";   // ustock = 米国の個別株(etf は米国ETF)

export interface Position {
  key: string;
  section: Section;
  code: string | null;
  name: string;
  kind: PosKind;
  qty: number;
  /** 取得単価(円・1株あたり)。口座が複数ある銘柄は、数量で加重した平均 */
  cost: number | null;
  /** 取得額の合計(円) */
  costTotal: number | null;
  /** 現在値(円・1株あたり) */
  price: number | null;
  /** 評価額(円) */
  value: number | null;
  /** 年間配当(円・税引前)。直近12か月の実績(予想の基準のときは、会社の予想)×株数。配当のデータがなければ null */
  dividend: number | null;
  dividendAfterTax: number | null;
  /** 現在値で見た利回り(%)・取得額で見た利回り(%) */
  yieldNow: number | null;
  yieldCost: number | null;
  /** 業種(日本株)・グループ(ETF)・「投資信託」など */
  group: string;
  size: Size | null;
  style: Style | null;
  stock?: Stock;
  etf?: Etf;
  /** J-REIT(日本株のデータになく、J-REITのデータにあるもの) */
  reit?: Etf;
  tier: Tier | null;
  /** 口座の数(特定・NISAなどで、同じ銘柄を複数持っているとき) */
  accounts: number;
  /** 画面に出す、補足(データにない、など) */
  note: string | null;
  /** 予想の基準なのに、予想が取れず、実績で代わりにした(日本株のみ。米国ETF・J-REITは、もともと予想を持たない) */
  usedActual?: boolean;
}

const sum = (xs: (number | null | undefined)[]): number => xs.reduce<number>((a, x) => a + (x ?? 0), 0);
const allNum = (xs: (number | null)[]): xs is number[] => xs.every((x) => x != null);

/** 同じ銘柄(口座違いも同じ)を、まとめるための、見分け。区分+コード(コードがなければ名前) */
export const holdingKey = (h: Pick<RawHolding, "section" | "code" | "name">): string => `${h.section}:${h.code ?? h.name}`;

/** 保有から、1つの銘柄(口座違いも、すべて)を取り除く。取り除く銘柄がなければ、そのまま返す */
/** 保有している日本株のコード(一覧の「保有」の印と、「保有のみ」の絞り込みに使う)。米国株・ETF・投資信託は、日本株の一覧には出ないので入れない */
export const heldCodes = (raw: readonly RawHolding[] | undefined): Set<string> =>
  new Set((raw ?? []).filter((h) => h.section === "jp" && h.code).map((h) => h.code as string));

export const removeHolding = (raw: RawHolding[], key: string): RawHolding[] => raw.filter((h) => holdingKey(h) !== key);

/** 保有を、データにある銘柄・ETFと結びつけ、同じ銘柄の複数の口座は、1つにまとめる。評価額の大きい順 */
export function buildPositions(raw: RawHolding[], stocks: Stock[], etfs: EtfDataset | null, reits: ReitDataset | null = null, basis: DivBasis = "actual"): Position[] {
  const byCode = new Map(stocks.map((s) => [s.code, s]));
  const byReit = new Map((reits?.reits ?? []).map((r) => [r.symbol, r]));
  const bySymbol = new Map((etfs?.etfs ?? []).map((e) => [e.symbol, e]));
  const fx = etfs?.fx?.rate ?? null;

  const groups = new Map<string, RawHolding[]>();
  for (const h of raw) {
    const k = holdingKey(h);
    groups.set(k, [...(groups.get(k) ?? []), h]);
  }

  const out: Position[] = [];
  for (const [key, hs] of groups) {
    const first = hs[0];
    const qty = sum(hs.map((h) => h.qty));
    const costs = hs.map((h) => (h.cost != null ? h.cost * h.qty : null));
    // 取得単価は、すべての口座で分かるときだけ出す(一部だけだと、平均がずれるため)
    const costNative = allNum(costs) ? sum(costs) / qty : null;
    const pos: Position = {
      key, section: first.section, code: first.code, name: first.name, kind: "other", qty,
      cost: null, costTotal: null, price: null, value: null, dividend: null, dividendAfterTax: null, yieldNow: null, yieldCost: null,
      group: "不明", size: null, style: null, tier: null, accounts: hs.length, note: null,
    };
    const csvValue = allNum(hs.map((h) => h.value)) ? sum(hs.map((h) => h.value)) : null;
    const csvPrice = hs.find((h) => h.price != null)?.price ?? null;

    if (first.section === "fund") {
      pos.kind = "fund"; pos.group = "投資信託";
      pos.value = csvValue;
      pos.cost = null;   // 投資信託の取得単価は、1万口あたりなど、単位がまちまちなので、使わない
      pos.note = "投資信託は、配当(分配金)を計算していません";
    } else if (first.section === "us") {
      const e = first.code ? bySymbol.get(first.code) : undefined;
      if (e && fx != null && e.metrics.price != null) {
        pos.kind = e.kind === "stock" ? "ustock" : "etf"; pos.etf = e; pos.group = e.kind === "stock" ? (e.sector ?? e.group) : e.group;
        pos.name = e.name;
        pos.price = e.metrics.price * fx;
        pos.value = qty * pos.price;
        // 外国株のCSVの取得単価は、ドルとして、円に直す(CSVに通貨の見出しがないため、ドルと見なす)
        pos.cost = costNative != null ? costNative * fx : null;
        const dps = (e.metrics.ttm_dividend ?? 0) * fx;
        pos.dividend = qty * dps;
        pos.dividendAfterTax = pos.dividend * (1 - US_TAX_EFFECTIVE);
      } else {
        pos.note = e ? "為替のデータがなく、円に直せません" : "このアプリにない米国株・ETFです(評価額・配当は計算しません。ティッカーを足せば、計算できます)";
      }
    } else {
      const s = first.code ? byCode.get(first.code) : undefined;
      pos.cost = costNative;
      if (s) {
        pos.kind = "stock"; pos.stock = s; pos.name = s.name; pos.group = s.sector ?? "不明";
        pos.size = s.size; pos.style = s.style; pos.tier = tierOf(s);
        pos.price = csvPrice ?? s.metrics.price;
        pos.value = csvValue ?? (pos.price != null ? qty * pos.price : null);
        const { dps, usedActual } = dividendPerShare(s, basis);   // 予想の基準で、予想が取れない銘柄は、実績で代わりにする
        pos.dividend = qty * dps;
        pos.dividendAfterTax = pos.dividend * (1 - JP_TAX);
        if (usedActual) pos.usedActual = true;
      } else if (first.code && byReit.has(first.code)) {
        // J-REIT(と、東証REIT指数連動ETFの1343)。日本株のデータにはなく、J-REITのデータにある。分配金は、日本株の配当と同じ税(20.315%)
        const r = byReit.get(first.code)!;
        pos.kind = "reit"; pos.reit = r; pos.name = r.name; pos.group = r.group;
        pos.price = csvPrice ?? r.metrics.price;
        pos.value = csvValue ?? (pos.price != null ? qty * pos.price : null);
        pos.dividend = qty * (r.metrics.ttm_dividend || 0);
        pos.dividendAfterTax = pos.dividend * (1 - JP_TAX);
      } else {
        pos.kind = first.code ? "stock" : "other";
        pos.price = csvPrice;
        pos.value = csvValue ?? (csvPrice != null ? qty * csvPrice : null);
        pos.note = first.code ? "このアプリのデータにない銘柄です(配当は計算しません)" : "証券コードを読み取れませんでした";
      }
    }
    pos.costTotal = pos.cost != null ? pos.cost * qty : null;
    if (pos.dividend != null && pos.value) pos.yieldNow = (pos.dividend / pos.value) * 100;
    if (pos.dividend != null && pos.costTotal) pos.yieldCost = (pos.dividend / pos.costTotal) * 100;
    out.push(pos);
  }
  return out.sort((a, b) => (b.value ?? -1) - (a.value ?? -1));
}

/** 画面の先頭の切り替え: すべて・日本株(Jリート込み)・米国株(ETF込み)・投資信託 */
export type AssetView = "all" | Section;

/** 切り替えで選んだ種類の銘柄だけにする("all" はそのまま) */
export const filterPositions = (ps: Position[], view: AssetView): Position[] => (view === "all" ? ps : ps.filter((p) => p.section === view));

/** 日本株と米国(ETF)の、配当の内訳。配当のデータがある銘柄だけで集計する */
export interface MarketDividend {
  /** 配当のデータがある銘柄の数と、その評価額(円) */
  count: number;
  value: number;
  dividend: number;
  dividendAfterTax: number;
  yieldNow: number | null;
  yieldCost: number | null;
}

/** 利回りの帯(下限以上・上限未満。%)。円グラフの色も、この順に、低い→高い */
export const YIELD_BANDS = [
  { label: "1%未満", to: 1, color: "#a78bfa" },
  { label: "1〜2%", to: 2, color: "#3b82f6" },
  { label: "2〜3%", to: 3, color: "#06b6d4" },
  { label: "3〜4%", to: 4, color: "#22c55e" },
  { label: "4〜5%", to: 5, color: "#f59e0b" },
  { label: "5%以上", to: Infinity, color: "#ef4444" },
] as const;
export const NO_YIELD_LABEL = "データなし";

/** 利回りの帯ごとの、評価額と銘柄 */
export interface YieldBand { label: string; color: string; weight: number; count: number; names: string[] }

/** 評価額のある銘柄を、利回り(取る関数)の帯に分ける。利回りが出せない銘柄は「データなし」(最後)。空の帯は残す(円グラフでは、除く) */
export function yieldBands(ps: Position[], pick: (p: Position) => number | null): YieldBand[] {
  const bands: YieldBand[] = [...YIELD_BANDS.map((b) => ({ label: b.label, color: b.color as string })), { label: NO_YIELD_LABEL, color: "#94a3b8" }]
    .map((b) => ({ ...b, weight: 0, count: 0, names: [] as string[] }));
  for (const p of ps) {
    if (!p.value || p.value <= 0) continue;
    const y = pick(p);
    const i = y == null ? bands.length - 1 : YIELD_BANDS.findIndex((b) => y < b.to);
    bands[i].weight += p.value; bands[i].count += 1; bands[i].names.push(p.name);
  }
  return bands;
}

export interface HoldingsSummary {
  count: number;
  /** 配当を、日本株と米国で分けたもの */
  byMarket: { jp: MarketDividend; us: MarketDividend };
  /** 評価額の合計(円)。評価額が出せない銘柄は含まない */
  value: number;
  /** 取得額と評価額の、両方がある銘柄だけの、損益(円)と、損益率(%) */
  pnl: number | null;
  pnlPct: number | null;
  /** 年間配当(税引前・税引後。円)。配当のデータがある銘柄の合計 */
  dividend: number;
  dividendAfterTax: number;
  /** 配当のデータがある銘柄の、評価額の合計に対する、現在の利回り(%)。取得額に対する利回り(%) */
  yieldNow: number | null;
  yieldCost: number | null;
  /** 評価額のうち、配当のデータがある銘柄の割合(0〜1)。低いと、利回りの信頼度が低い */
  coverage: number;
  /** 銘柄の比率。日本株・米国・投資信託で、それぞれ分ける(それぞれの中での、評価額の比率) */
  byPosition: Record<Section, Share[]>;
  byGroup: Share[];
  bySize: Share[];
  byStyle: Share[];
  byTier: Share[];
  byAsset: Share[];
  /** 利回りの分布(評価額の比率)。現在利回り・取得利回りそれぞれ */
  byYield: { now: YieldBand[]; cost: YieldBand[] };
}

const ASSET: Record<PosKind, string> = { stock: "日本株", reit: "Jリート", etf: "米国ETF", ustock: "米国株", fund: "投資信託", other: "その他" };

function shares(ps: Position[], label: (p: Position) => string | null): Share[] {
  const m = new Map<string, number>();
  for (const p of ps) {
    const l = label(p);
    if (l && p.value) m.set(l, (m.get(l) ?? 0) + p.value);
  }
  return [...m.entries()].map(([label, weight]) => ({ label, weight })).sort((a, b) => b.weight - a.weight);
}

function marketDividend(ps: Position[]): MarketDividend {
  const d = ps.filter((p) => p.dividend != null && p.value != null && p.value > 0);
  const value = sum(d.map((p) => p.value));
  const dividend = sum(d.map((p) => p.dividend));
  const c = d.filter((p) => p.costTotal != null && p.costTotal > 0);
  return {
    count: d.length, value, dividend, dividendAfterTax: sum(d.map((p) => p.dividendAfterTax)),
    yieldNow: value > 0 ? (dividend / value) * 100 : null,
    yieldCost: c.length ? (sum(c.map((p) => p.dividend)) / sum(c.map((p) => p.costTotal))) * 100 : null,
  };
}

export function summarize(ps: Position[]): HoldingsSummary {
  const valued = ps.filter((p) => p.value != null && p.value > 0);
  const value = sum(valued.map((p) => p.value));
  const withDiv = valued.filter((p) => p.dividend != null);
  const divValue = sum(withDiv.map((p) => p.value));
  const dividend = sum(withDiv.map((p) => p.dividend));
  const pnlSet = valued.filter((p) => p.costTotal != null && p.costTotal > 0);
  const pnlCost = sum(pnlSet.map((p) => p.costTotal));
  const costSet = withDiv.filter((p) => p.costTotal != null && p.costTotal > 0);
  return {
    count: ps.length,
    byMarket: { jp: marketDividend(ps.filter((p) => p.section === "jp")), us: marketDividend(ps.filter((p) => p.section === "us")) },
    value,
    pnl: pnlSet.length ? sum(pnlSet.map((p) => p.value)) - pnlCost : null,
    pnlPct: pnlSet.length && pnlCost > 0 ? ((sum(pnlSet.map((p) => p.value)) - pnlCost) / pnlCost) * 100 : null,
    dividend,
    dividendAfterTax: sum(withDiv.map((p) => p.dividendAfterTax)),
    yieldNow: divValue > 0 ? (dividend / divValue) * 100 : null,
    yieldCost: costSet.length ? (sum(costSet.map((p) => p.dividend)) / sum(costSet.map((p) => p.costTotal))) * 100 : null,
    coverage: value > 0 ? divValue / value : 0,
    byPosition: {
      jp: valued.filter((p) => p.section === "jp").map((p) => ({ label: p.name, weight: p.value as number })),
      us: valued.filter((p) => p.section === "us").map((p) => ({ label: p.name, weight: p.value as number })),
      fund: valued.filter((p) => p.section === "fund").map((p) => ({ label: p.name, weight: p.value as number })),
    },
    byGroup: shares(valued, (p) => p.group),
    bySize: shares(valued, (p) => p.size),
    byStyle: shares(valued, (p) => p.style),
    byTier: shares(valued, (p) => p.tier),
    byAsset: shares(valued, (p) => ASSET[p.kind]),
    byYield: { now: yieldBands(valued, (p) => p.yieldNow), cost: yieldBands(valued, (p) => p.yieldCost) },
  };
}

/** 保有の一覧の、並べ替えの列。比率は、評価額の大きさと同じ順なので、評価額と同じに並ぶ */
export type HoldSortKey = "name" | "value" | "yieldNow" | "yieldCost" | "dividend" | "tier";
export const HOLD_SORT_KEYS: readonly HoldSortKey[] = ["name", "value", "yieldNow", "yieldCost", "dividend", "tier"];
export interface HoldSort { key: HoldSortKey; dir: 1 | -1 }
/** 初めは、評価額の大きい順(読み込んだ直後の並びと同じ) */
export const defaultHoldSort: HoldSort = { key: "value", dir: -1 };
/** 列を初めて押したときの並び順。銘柄名は五十音の昇順、数字は大きい順、判定は良い順(厳選が先) */
export const defaultHoldDir = (k: HoldSortKey): 1 | -1 => (k === "name" ? 1 : -1);

const TIER_RANK: Record<Tier, number> = { 厳選: 6, 候補: 5, 条件待ち: 4, 注目: 3, 様子見: 2, 見送り: 1 };
const jaCollator = new Intl.Collator("ja");

/** 保有の並べ替え。値のない銘柄(利回りが出せない、判定がない、など)は、昇順でも降順でも、最後に置く。同じ値のときは、評価額の大きい順→名前順 */
export function sortPositions(rows: readonly Position[], key: HoldSortKey, dir: 1 | -1): Position[] {
  const tie = (a: Position, b: Position) => (b.value ?? -1) - (a.value ?? -1) || jaCollator.compare(a.name, b.name);
  if (key === "name") return [...rows].sort((a, b) => jaCollator.compare(a.name, b.name) * dir || tie(a, b));
  const val = (p: Position): number | null => (key === "tier" ? (p.tier ? TIER_RANK[p.tier] : null) : p[key]);
  return [...rows].sort((a, b) => {
    const x = val(a), y = val(b);
    if (x === null || y === null) return x === y ? tie(a, b) : x === null ? 1 : -1;
    return (x - y) * dir || tie(a, b);
  });
}
