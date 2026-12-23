import type { Etf, EtfDataset, EtfFx, EtfVix } from "../types";
import { bigJpy, bigUsd, jpy, usd } from "./format";

export type EtfSortKey =
  | "symbol" | "name" | "price" | "yield" | "buyYield" | "expense" | "cagr" | "inc" | "nocut" | "ret1" | "ret3" | "aum" | "mcap" | "per" | "payout" | "pbr" | "ltv" | "payoutFfo";
export type EtfSortDir = 1 | -1;

export interface EtfFilters {
  query: string;
  /** "" = すべてのグループ */
  group: string;
  minYield: number;
  /** 現在の利回りが目安利回り以上のものだけ */
  onlyZone: boolean;
}

/** 金額の表示: ドル、または円(最新の為替で換算) */
export type Ccy = "usd" | "jpy";

export interface EtfPrefs extends EtfFilters {
  sortKey: EtfSortKey;
  sortDir: EtfSortDir;
  ccy: Ccy;
}

/** 金額を、ドルか円で表示するための道具(円のときは、最新の円/ドルで換算) */
export interface Money {
  ccy: Ccy;
  rate: number;
  price: (v: number | null | undefined) => string;
  big: (v: number | null | undefined) => string;
}

/** 円で見られるのは、為替が取れているときだけ。取れていなければ、ドルのまま */
export function makeMoney(ds: Pick<EtfDataset, "fx"> | null, ccy: Ccy): Money {
  const rate = ds?.fx?.rate;
  if (ccy === "jpy" && rate) {
    return { ccy, rate, price: (v) => (v == null ? "-" : jpy(v * rate)), big: (v) => (v == null ? "-" : bigJpy(v * rate)) };
  }
  return { ccy: "usd", rate: 1, price: usd, big: bigUsd };
}

export const ETF_PREFS_KEY = "etf-prefs-v1";
export const REIT_PREFS_KEY = "reit-prefs-v1";   // J-REITの一覧の絞り込み・並び順(ETFと同じ形で、別に保存する)
export const defaultEtfPrefs: EtfPrefs = { query: "", group: "", minYield: 0, onlyZone: false, sortKey: "yield", sortDir: -1, ccy: "usd" };

/** 利回り(%)。円を選んだときは、円建て = 円に換算した直近12か月の分配金(受け取った日の為替) ÷ 円に換算した今の株価(最新の為替)。
 * 円安が進んだ分だけ、ドル建てより低く出る。円建ての分配金が取れていなければ、ドル建てのまま */
export function etfYield(e: Etf, ccy: Ccy = "usd", rate = 1): number | null {
  const ttm = e.jpy?.ttm_dividend, px = e.metrics.price;
  if (ccy === "jpy" && ttm != null && px > 0 && rate > 0 && e.metrics.yield != null) return (ttm / (px * rate)) * 100;
  return e.metrics.yield;
}

type Value = number | string | null;
const accessors: Record<EtfSortKey, (e: Etf, ccy: Ccy, rate: number) => Value> = {
  symbol: (e) => e.symbol,
  name: (e) => e.name,
  price: (e) => e.metrics.price,
  yield: (e, ccy, rate) => etfYield(e, ccy, rate),
  buyYield: (e) => e.metrics.buy_yield,
  expense: (e) => e.metrics.expense_ratio,
  cagr: (e) => e.metrics.div_cagr_5y ?? e.metrics.div_cagr_3y,
  inc: (e) => e.metrics.increase_years,
  nocut: (e) => e.metrics.nocut_years,
  ret1: (e, c) => (c === "jpy" && e.jpy ? e.jpy.ret_1y : e.metrics.ret_1y),
  ret3: (e, c) => (c === "jpy" && e.jpy ? e.jpy.ret_3y : e.metrics.ret_3y),
  aum: (e) => e.metrics.aum,
  mcap: (e) => e.company?.market_cap ?? e.metrics.market_cap ?? null,
  per: (e) => e.company?.per ?? null,
  payout: (e) => e.company?.payout ?? null,
  pbr: (e) => e.metrics.pbr ?? null,
  ltv: (e) => e.metrics.ltv ?? null,
  payoutFfo: (e) => e.metrics.payout_ffo ?? null,
};
const isEtfSortKey = (k: unknown): k is EtfSortKey => typeof k === "string" && k in accessors;

/** 初めて押したときの並び順。コード・名称・経費率・PBR(低いほど良い)は昇順、それ以外は大きい順 */
export const defaultEtfDir = (k: EtfSortKey): EtfSortDir => (k === "symbol" || k === "name" || k === "expense" || k === "per" || k === "payout" || k === "pbr" || k === "ltv" || k === "payoutFfo" ? 1 : -1);

/** 分配金を出さないETF(金の現物など)か。利回り・目安・分配の成長は出せない */
export const noDividends = (e: Etf): boolean => e.annual_dividends.length === 0 && e.metrics.payments_12m === 0;

/** 現在の利回りが、目安利回り以上か(目安がなければ false) */
export const etfInZone = (e: Etf): boolean => (e.metrics.to_buy_pct ?? 1) <= 0;

/**
 * ETFの買い時フラグ。日本株の「買い時」と違い、決算がないので、利回りの位置だけで決める簡易な判定。
 *  - "buy"   : 利回りが目安(過去10年の月末利回りの上位20%ライン)以上で、直近の通年の分配が減っていない
 *  - "check" : 利回りは目安以上だが、直近の通年の分配が減っている(利回りが、株価の下落や、分配の不安定さで高く出ている可能性)
 *  - null    : 目安未満、目安が出せない、分配金なし(金など)
 */
export type FxTone = "weak" | "mid" | "strong";
export interface FxLevel { tone: FxTone; label: string; /** 取得期間の中での、円安のほうからの順位(%)。1が最も円安 */ top: number; note: string }

/** 円/ドルの水準。円安の高値圏(期間中の上位20%)・円高の水準(下位20%)・中間。水準のデータがなければ null */
export function fxLevel(fx: EtfFx | null | undefined): FxLevel | null {
  const p = fx?.percentile;
  if (p == null) return null;
  const top = Math.max(1, 100 - p);
  if (p >= 80) return { tone: "weak", label: "円安の高値圏", top, note: "円安のときに、ドル建てのETFを買うことになります。円高に戻ると、ドル建ての株価が変わらなくても、円では目減りします。" };
  if (p <= 20) return { tone: "strong", label: "円高の水準", top, note: "円高のときに、ドル建てのETFを買うことになります。円安に戻ると、円では目増しします(為替は、予想できません)。" };
  return { tone: "mid", label: "中間の水準", top, note: "期間中の、中ほどの水準です。" };
}

export type VixTone = "calm" | "mid" | "warn" | "fear" | "panic";
export interface VixLevel { tone: VixTone; label: string; note: string }

/**
 * VIXの水準の区分(一般に使われる目安)。from以上・次のfrom未満。画面の「どんな状況か」の一覧と、判定の両方が、これを使う。
 * move=30日予想変動幅。VIXは、S&P500の変動を1年あたりに直した値なので、÷√12(約3.46)で、1か月の幅になる(約68%の確率で収まる、という意味)。
 */
export const VIX_LEVELS: (VixLevel & { from: number; range: string; move: string; history: string })[] = [
  { from: 0, range: "15未満", move: "±4.3%未満", tone: "calm", label: "平穏", note: "市場は落ち着いていて、楽観に偏っています。急な下落への備えは薄くなりがちです。",
    history: "落ち着き・楽観偏重。株価が安定して上がっている時期に多い水準です。" },
  { from: 15, range: "15〜20", move: "±4.3〜5.8%", tone: "mid", label: "平常", note: "ふだんの水準です。",
    history: "平常・安定圏。長い目で見た平均に近い、ふつうの状態です。" },
  { from: 20, range: "20〜30", move: "±5.8〜8.7%", tone: "warn", label: "警戒", note: "不安が強まっています。株価が荒れやすく、ETFの利回りが、株価の下落で高く出ていることがあります。",
    history: "警戒感が上昇している時期です。景気や金利、決算への不安で、株価が動きやすくなります。" },
  { from: 30, range: "30〜40", move: "±8.7〜11.5%", tone: "fear", label: "強い警戒", note: "市場が強い不安の中にあります。株価が大きく動きやすい局面です。落ち着くまで、待つ考え方もあります。",
    history: "強い警戒・荒れた相場。大きな下落の最中に出て、1日で数%動くことも珍しくありません。" },
  { from: 40, range: "40以上", move: "±11.5%以上", tone: "panic", label: "パニック", note: "市場が混乱しています。めったに出ない水準で、株価が、極端に動きやすい局面です。",
    history: "パニック・危機的局面。2008年のリーマン・ショックや、2020年3月のコロナ・ショックでは、80前後まで上がりました。" },
];

/** VIXの水準。VIXがなければ null。買い時・要確認の判定には使わない */
export function vixLevel(vix: Pick<EtfVix, "value"> | null | undefined): VixLevel | null {
  const v = vix?.value;
  if (v == null) return null;
  const lv = [...VIX_LEVELS].reverse().find((l) => v >= l.from) ?? VIX_LEVELS[0];
  return { tone: lv.tone, label: lv.label, note: lv.note };
}

export type EtfBuy = "buy" | "check" | null;
export const etfBuy = (e: Etf): EtfBuy => (!etfInZone(e) || noDividends(e) ? null : e.metrics.nocut_years >= 1 ? "buy" : "check");

/** 米国の個別株か(ETFではないか)。「米国ETF」と「米国株」のタブを分けるのに使う */
export const isUsStock = (e: Etf): boolean => e.kind === "stock";
export const US_STOCK_PREFS_KEY = "us-stock-prefs-v1";

export function filterEtfs(etfs: Etf[], f: EtfFilters, ccy: Ccy = "usd", rate = 1): Etf[] {
  const needle = f.query.trim().toLowerCase();
  return etfs.filter(
    (e) =>
      (!needle || e.symbol.toLowerCase().includes(needle) || e.name.toLowerCase().includes(needle) || (e.name_en ?? "").toLowerCase().includes(needle)) &&
      (!f.group || e.group === f.group) &&
      (etfYield(e, ccy, rate) ?? 0) >= f.minYield &&
      (!f.onlyZone || etfInZone(e)),
  );
}

/** 値が取れていないETFは、昇順・降順のどちらでも最後。同じ値のときは、ティッカー順 */
export function sortEtfs(etfs: Etf[], key: EtfSortKey, dir: EtfSortDir, ccy: Ccy = "usd", rate = 1): Etf[] {
  const get = accessors[key];
  return [...etfs].sort((a, b) => {
    const x = get(a, ccy, rate), y = get(b, ccy, rate);
    if (x == null || y == null) return x == null && y == null ? a.symbol.localeCompare(b.symbol) : x == null ? 1 : -1;
    return (x > y ? 1 : x < y ? -1 : 0) * dir || a.symbol.localeCompare(b.symbol);
  });
}

const num = (v: unknown, d: number) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? v : d);

/** 保存された値(信用できない)を検証して、EtfPrefs にする。形が合わない項目は初期値に戻す。 */
export function normalizeEtfPrefs(raw: unknown, fallback: EtfPrefs = defaultEtfPrefs): EtfPrefs {
  if (typeof raw !== "object" || raw === null) return fallback;
  const r = raw as Record<string, unknown>;
  return {
    query: typeof r.query === "string" ? r.query : fallback.query,
    group: typeof r.group === "string" ? r.group : fallback.group,
    minYield: num(r.minYield, fallback.minYield),
    onlyZone: typeof r.onlyZone === "boolean" ? r.onlyZone : fallback.onlyZone,
    sortKey: isEtfSortKey(r.sortKey) ? r.sortKey : fallback.sortKey,
    sortDir: r.sortDir === 1 || r.sortDir === -1 ? r.sortDir : fallback.sortDir,
    ccy: r.ccy === "jpy" || r.ccy === "usd" ? r.ccy : fallback.ccy,
  };
}
