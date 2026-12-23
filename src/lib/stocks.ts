import { policyRank } from "./policy";
import { forecastWarn, yieldFor, type DivBasis } from "./dividend";
import type { Market, PolicyType, Size, Stock, Style } from "../types";
import { presetMatches, type PresetId } from "./presets";
import { passCount } from "./watch";
import { finalScore } from "./finalScore";
import { dividendDates, daysUntil, todayIso } from "./exDividend";
import { mixCoef } from "./mix";

export type SortKey =
  | "fav" | "code" | "name" | "sector" | "size" | "style" | "price" | "yield" | "avg" | "yieldDev" | "cagr" | "roe"
  | "buyYield" | "toBuy" | "inc" | "nocut" | "payout" | "per" | "pbr" | "mix" | "cap" | "score"
  | "valueScore" | "stability" | "growth"   // 3つの点数
  | "reach" | "market" | "lastBuy" | "policy" | "cutrisk"   // 配当方針の種類(累進配当が先頭)・ 到達率(現在の利回り÷目安利回り)・市場区分・配当をもらう期限(権利付き最終日)
  | "pass"   // チェックリスト(10項目)の○の数
  | "final"  // 総合点(参考)(判定点×70% + チェックの達成率×30%)
  | "stock" | "buy";   // 複数の情報をまとめた列(銘柄=銘柄名、買い時=スコアで並べ替え)
export type SortDir = 1 | -1;

export interface Filters {
  query: string;
  minYield: number;
  minNocut: number;
  /** 最低時価総額(億円) */
  minCap: number;
  onlyBuy: boolean;
  onlyFav: boolean;
  /** 自分の保有銘柄(ポートフォリオで読み込んだCSV)だけ */
  onlyHeld: boolean;
  /** チェックリスト(10項目)で、○がこの数以上(0=絞り込まない) */
  minPass: number;
  minFinal: number;
  /** 優良銘柄のみ */
  onlyQuality: boolean;
  /** 長期保有向き(実績が長い王道)のみ */
  onlyLongTerm: boolean;
  /** 減配リスクが「低」の銘柄のみ(判定できない銘柄は出ない) */
  onlyLowRisk: boolean;
  /** 減配リスクが「高」の銘柄を除く(中・低・判定不可は残る) */
  noHighRisk: boolean;
  /** "" = すべて */
  size: Size | "";
  style: Style | "";
  /** 市場区分。"" = すべて */
  market: Market | "";
  /** 業種(東証33業種。JPXの一覧の名前)。"" = すべて */
  sector: string;
  /** 決算月(1〜12)。0 = すべて */
  fyMonth: number;
  /** 次の決算発表が、この日数以内(予定日が分かる銘柄だけ)。0 = 絞り込まない */
  earnDays: number;
  /** 利回りの背景: increase=増配(配当が増えた) / drop=株価の大幅下落 / ""=すべて(「両方」は、どちらにも含む) */
  cause: "" | "increase" | "drop";
  /** 配当方針の種類(tickers.json で調べた銘柄だけ付く)。"" = すべて */
  policyType: PolicyType | "";
  /** 借金: free=無借金のみ / net=実質無借金以上(無借金+実質無借金) / ""=すべて。判定できない銘柄(金融業など)は、どちらを選んでも出ない */
  debtFree: "" | "free" | "net";
  /** ワンクリックの絞り込み(presets.ts)。"" = 使わない。ほかの絞り込みと、あわせて使える */
  preset: PresetId | "";
}

export const defaultFilters: Filters = { query: "", minYield: 0, minNocut: 0, minCap: 0, minPass: 0, minFinal: 0, onlyBuy: false, onlyFav: false, onlyHeld: false, onlyQuality: false, onlyLongTerm: false, onlyLowRisk: false, noHighRisk: false, market: "", sector: "", policyType: "", debtFree: "", fyMonth: 0, earnDays: 0, size: "", style: "", cause: "", preset: "" };

/** 初期値から変わっている絞り込みの数(検索の文字も1つと数える)。0 なら、リセットする必要がない */
export function changedFilterCount(f: Filters): number {
  return (Object.keys(defaultFilters) as (keyof Filters)[]).filter((k) => f[k] !== defaultFilters[k]).length;
}

/** 並べ替え用の順序(大型→小型、ディフェンシブ→景気敏感) */
const STYLE_ORDER: Record<Style, number> = { ディフェンシブ: 0, 中間: 1, 景気敏感: 2 };

/** 3つの点数(割安度・安定性・成長性)の1つ。古いデータや、使える指標がなければnull */
export const groupScore = (s: Stock, key: "value" | "stability" | "growth"): number | null =>
  s.signal.groups?.find((g) => g.key === key)?.score ?? null;

type Value = number | string | null;
/** 到達率(%)=現在の利回り÷目安利回り(過去10年の月末利回りの上位20%ライン)。100以上なら、買い時圏。どちらかが取れなければ null */
export const reachPct = (s: Stock): number | null => {
  const y = s.metrics.yield, b = s.metrics.buy_yield;
  return y != null && b != null && b > 0 ? (y / b) * 100 : null;
};

const MARKET_ORDER: Record<Market, number> = { プライム: 0, スタンダード: 1, グロース: 2 };

/** 次の決算発表までの日数(今日=0)。予定日がない・過去の日付・読めない日付は null。today は、テスト用に差し替えられる */
export function daysToEarnings(s: Stock, today: Date = new Date()): number | null {
  const d = s.earnings_date;
  if (!d || !/^\d{4}-\d{2}-\d{2}$/.test(d)) return null;
  const t = Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10));
  const base = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  const n = Math.round((t - base) / 86400000);
  return n >= 0 ? n : null;
}

/** 配当をもらう期限(権利付き最終日)までの日数(今日=0)。権利落ち日がない・期限を過ぎた・読めない日付は null。today は、テスト用に差し替えられる */
export function daysToLastBuy(s: Stock, today: Date = new Date()): number | null {
  const k = dividendDates(s.ex_div_date);
  if (!k) return null;
  const n = daysUntil(k.lastBuy, todayIso(today));
  return n >= 0 ? n : null;
}

const accessors: Record<SortKey, (s: Stock, fav: boolean) => Value> = {
  fav: (_, fav) => (fav ? 1 : 0),
  code: (s) => s.code,
  name: (s) => s.name,
  sector: (s) => s.sector,
  size: (s) => s.metrics.market_cap,     // 規模の列は、時価総額の順(大きい順が初期)。区分(大型など)は、時価総額に近い順になる
  style: (s) => (s.style ? STYLE_ORDER[s.style] : null),
  price: (s) => s.metrics.price,
  yield: (s) => s.metrics.yield,
  avg: (s) => s.metrics.yield_avg,
  yieldDev: (s) => s.metrics.yield_dev,
  cagr: (s) => s.metrics.dividend_cagr,
  roe: (s) => s.metrics.roe,
  buyYield: (s) => s.metrics.buy_yield,
  toBuy: (s) => s.metrics.to_buy_pct,
  inc: (s) => s.metrics.increase_years,
  nocut: (s) => s.metrics.nocut_years,
  payout: (s) => s.metrics.payout,
  per: (s) => s.metrics.per,
  pbr: (s) => s.metrics.pbr,
  mix: (s) => mixCoef(s),     // PER×PBR(低い順が初期)
  cap: (s) => s.metrics.market_cap,
  score: (s) => s.signal.score,
  valueScore: (s) => groupScore(s, "value"),
  stability: (s) => groupScore(s, "stability"),
  growth: (s) => groupScore(s, "growth"),
  pass: (s) => (s.checklist ? passCount(s) : null),
  final: finalScore,
  stock: (s) => s.name,
  buy: (s) => s.signal.score,
  reach: reachPct,
  market: (s) => (s.market ? MARKET_ORDER[s.market] : null),
  cutrisk: (s) => (s.cut_risk?.level ? s.cut_risk.pts : null),     // 減配リスクの危険の点(小さい=安全が先。判定不可の銘柄は、いつも末尾)
  policy: (s) => policyRank(s.policy_type),     // 累進配当 → 安定配当 → … の順(種類のない銘柄は、いつも末尾)
  lastBuy: (s) => daysToLastBuy(s),     // 期限が近い順(権利落ち日がない銘柄は、いつでも末尾)
};

/** 文字列の列と「買い時まで」(小さい=買い時に近い)は昇順、それ以外の数値の列は降順を初期の並び順にする */
export const defaultDir = (key: SortKey): SortDir =>
  key === "code" || key === "name" || key === "stock" || key === "sector" || key === "style" || key === "toBuy"
  || key === "market" || key === "lastBuy" || key === "policy" || key === "cutrisk" || key === "per" || key === "pbr" || key === "mix" ? 1 : -1;   // PER・PBR・MIXは、低い(割安)順が初期

/** 利回り偏差値が60以上(過去平均より1標準偏差以上高い)なら割安寄りとして強調する */
export const isHighDev = (s: Stock): boolean => (s.metrics.yield_dev ?? 0) >= 60;

/** 現在の利回りが買い時利回り以上(=買い時圏)か */
export const inBuyZone = (s: Stock): boolean => (s.metrics.to_buy_pct ?? 1) <= 0;

/**
 * 一覧の「利回り」を、緑にするか。いま見ている配当の基準(実績/会社予想)の利回りが、目安利回り以上のとき。
 * 予想は、実績と大きく違う銘柄(fwd_warn。株式分割などで基準がずれている疑い)では、買い時圏と言い切れないので、緑にしない(⚠を出す)
 */
export const yieldInZone = (s: Stock, basis: DivBasis): boolean => {
  if (basis === "actual") return inBuyZone(s);
  const y = yieldFor(s, basis), b = s.metrics.buy_yield;
  return y != null && b != null && !(basis === "forecast" && forecastWarn(s)) && y >= b;
};

/** 「長期保有向き」の基準。実績(配当を減らさず、増やし続けた年数)と、会社の大きさだけで決める。利回りの高さ・ROE・配当性向は問わない(優良とは別の印) */
export const LONGTERM = { minNocut: 15, minIncrease: 10, minCapOku: 1000 } as const;
export const isLongTerm = (s: Stock): boolean =>
  s.metrics.nocut_years >= LONGTERM.minNocut && s.metrics.increase_years >= LONGTERM.minIncrease && (s.metrics.market_cap ?? 0) >= LONGTERM.minCapOku * 1e8;

export function filterStocks(stocks: Stock[], f: Filters, favs: ReadonlySet<string>, held: ReadonlySet<string> = new Set(), today: Date = new Date(), basis: DivBasis = "actual"): Stock[] {
  const needle = f.query.trim().toLowerCase();
  return stocks.filter(
    (s) =>
      (!needle || (s.code + s.name).toLowerCase().includes(needle)) &&
      (yieldFor(s, basis) ?? 0) >= f.minYield &&
      s.metrics.nocut_years >= f.minNocut &&
      (f.minCap <= 0 || (s.metrics.market_cap ?? 0) >= f.minCap * 1e8) &&
      (f.minPass <= 0 || passCount(s) >= f.minPass) &&
      (f.minFinal <= 0 || (finalScore(s) ?? -1) >= f.minFinal) &&
      (!f.onlyBuy || s.signal.label === "買い時") &&
      (!f.onlyFav || favs.has(s.code)) &&
      (!f.onlyHeld || held.has(s.code)) &&
      (!f.onlyQuality || s.quality) &&
      (!f.onlyLongTerm || isLongTerm(s)) &&
      (!f.onlyLowRisk || s.cut_risk?.level === "低") &&
      (!f.noHighRisk || s.cut_risk?.level !== "高") &&
      (!f.size || s.size === f.size) &&
      (!f.style || s.style === f.style) &&
      (!f.market || s.market === f.market) &&
      (!f.sector || s.sector === f.sector) &&
      (!f.policyType || s.policy_type === f.policyType) &&
      (!f.debtFree || (f.debtFree === "free" ? s.metrics.debt_status === "無借金" : s.metrics.debt_status === "無借金" || s.metrics.debt_status === "実質無借金")) &&
      (f.fyMonth <= 0 || s.metrics.fy_month === f.fyMonth) &&
      (f.earnDays <= 0 || (daysToEarnings(s, today) ?? Infinity) <= f.earnDays) &&
      (!f.cause || s.metrics.yield_cause === f.cause || s.metrics.yield_cause === "both") &&
      (!f.preset || presetMatches(f.preset, s)),
  );
}

/** 値なし(null)は並び順に関係なく常に末尾 */
export function sortStocks(stocks: Stock[], key: SortKey, dir: SortDir, favs: ReadonlySet<string>, basis: DivBasis = "actual"): Stock[] {
  const get = key === "yield" && basis !== "actual" ? (s: Stock) => yieldFor(s, basis) : accessors[key];
  return [...stocks].sort((a, b) => {
    const x = get(a, favs.has(a.code)), y = get(b, favs.has(b.code));
    if (x == null) return y == null ? 0 : 1;
    if (y == null) return -1;
    return (x > y ? 1 : x < y ? -1 : 0) * dir;
  });
}

/** 全銘柄の中で最も新しい株価の日付(YYYY-MM-DD)。なければ null */
export function latestPriceDate(stocks: Stock[]): string | null {
  let latest: string | null = null;
  for (const s of stocks) {
    const d = s.metrics.price_date;
    if (d && (latest === null || d > latest)) latest = d;
  }
  return latest;
}

/** 最新の日付より古い株価か(取引停止・取得の遅れなど)。表示で注意を促す */
export const isStalePrice = (s: Stock, latest: string | null): boolean =>
  latest !== null && s.metrics.price_date != null && s.metrics.price_date < latest;
