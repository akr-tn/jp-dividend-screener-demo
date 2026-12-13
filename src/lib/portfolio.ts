import type { Etf, EtfDataset, Stock } from "../types";

/**
 * おすすめポートフォリオ。いまのデータ(総合スコア・優良・利回り・ETFの指標)から、機械的に組み合わせを作る。
 * 日本株と米国ETFは別々に作る。どちらも「安定重視・バランス・高利回り重視」の3つの型。
 * 判断の材料を並べるだけで、投資の助言ではない(過去の実績で、将来は保証されない)。
 */

export type Market = "jp" | "us";
export type PortfolioType = "stable" | "balanced" | "yield";
export const PORTFOLIO_TYPES: PortfolioType[] = ["stable", "balanced", "yield"];

export const TYPE_INFO: Record<PortfolioType, { label: string; summary: string }> = {
  stable: { label: "安定重視", summary: "減配の心配が小さく、値動きが穏やかなものを中心に。利回りは控えめ。" },
  balanced: { label: "バランス", summary: "利回り・安定性・成長性・割安度の、総合点が高いものを。" },
  yield: { label: "高利回り重視", summary: "利回りの高いものを中心に。ただし、減配や急落の兆しがあるものは外す。" },
};

/** 1銘柄(1ETF)の提案 */
export interface Holding {
  kind: "stock" | "etf";
  /** 銘柄コード or ETFのシンボル */
  id: string;
  name: string;
  /** 日本株: 業種。ETF: グループ */
  tag: string;
  /** 比率(0〜1。合計1) */
  weight: number;
  /** 現在の株価。日本株は円、ETFはドル */
  price: number | null;
  /** 売買単位(日本株は100株、ETFは1口) */
  unit: number;
  yield: number | null;
  /** 1株(1口)あたりの年間配当(直近12か月。日本株は円、ETFはドル) */
  dps: number | null;
  /** 選んだ理由(短い言葉) */
  reasons: string[];
  /** 日本株だけ */
  size?: Stock["size"];
  style?: Stock["style"];
  score?: number;
  nocut?: number;
  /** ETFだけ */
  role?: string;
  expense?: number | null;
  ret5?: number | null;
}

export interface Portfolio {
  holdings: Holding[];
  /** 条件を満たす候補が少ないなど、画面に出す補足 */
  notes: string[];
}

const MAX_PER_SECTOR = 2;
const MIN_TURNOVER = 1e8;   // 1日の平均売買代金(円)。優良の基準と同じ

const groupScore = (s: Stock, key: "value" | "stability" | "growth"): number | null =>
  s.signal.groups?.find((g) => g.key === key)?.score ?? null;

/** 同じ業種は MAX_PER_SECTOR 銘柄までにして、点数の高い順に n 銘柄を選ぶ */
export function pickDiversified<T>(cands: T[], n: number, key: (t: T) => number, sector: (t: T) => string, cap = MAX_PER_SECTOR): T[] {
  const sorted = [...cands].sort((a, b) => key(b) - key(a));
  const count = new Map<string, number>();
  const out: T[] = [];
  for (const c of sorted) {
    const sec = sector(c);
    if ((count.get(sec) ?? 0) >= cap) continue;
    count.set(sec, (count.get(sec) ?? 0) + 1);
    out.push(c);
    if (out.length >= n) break;
  }
  return out;
}

const liquid = (s: Stock) => s.metrics.avg_turnover == null || s.metrics.avg_turnover >= MIN_TURNOVER;
const clean = (s: Stock) => s.signal.warnings.length === 0 && s.signal.label !== "見送り" && s.metrics.yield != null && liquid(s);

interface JpPlan { n: number; pool: (s: Stock) => boolean; key: (s: Stock) => number; why: string }

const JP_PLANS: Record<PortfolioType, JpPlan> = {
  stable: {
    n: 10,
    pool: (s) => s.quality && clean(s),
    // 安定性60%+総合点40%。規模の大きいもの・景気に左右されにくいもの(ディフェンシブ)に、少し加点する
    key: (s) => 0.6 * (groupScore(s, "stability") ?? 0) + 0.4 * s.signal.score + (s.size === "大型" ? 8 : s.size === "中型" ? 4 : 0) + (s.style === "ディフェンシブ" ? 6 : 0),
    why: "優良銘柄から、安定性と総合点の高い順(大型・中型、ディフェンシブに少し加点)",
  },
  balanced: {
    n: 12,
    pool: (s) => clean(s) && s.metrics.nocut_years >= 10 && (s.metrics.yield ?? 0) >= 3,
    key: (s) => s.signal.score,
    why: "非減配10年以上・利回り3%以上から、総合点の高い順",
  },
  yield: {
    n: 12,
    pool: (s) => clean(s) && s.metrics.nocut_years >= 10 && (s.metrics.yield ?? 0) >= 4
      && (s.metrics.payout == null || s.metrics.payout <= 80) && !s.metrics.drop_weak,
    key: (s) => (s.metrics.yield ?? 0) + s.signal.score / 1000,
    why: "非減配10年以上・配当性向80%以下・業績の弱い急落なしから、利回りの高い順",
  },
};

function stockReasons(s: Stock, type: PortfolioType): string[] {
  const m = s.metrics;
  const r: string[] = [];
  if (s.quality) r.push("優良");
  r.push(`非減配${m.nocut_years}年`);
  if (m.increase_years >= 3) r.push(`連続増配${m.increase_years}年`);
  r.push(`利回り${(m.yield ?? 0).toFixed(2)}%`);
  r.push(`総合${s.signal.score}点`);
  const st = groupScore(s, "stability");
  if (type === "stable" && st != null) r.push(`安定性${st}点`);
  if (m.payout != null) r.push(`配当性向${m.payout.toFixed(0)}%`);
  if (s.signal.label === "買い時") r.push("買い時");
  return r;
}

/** 日本株のポートフォリオ。比率は、均等(1銘柄あたり 1/銘柄数) */
export function buildJpPortfolio(stocks: Stock[], type: PortfolioType): Portfolio {
  const plan = JP_PLANS[type];
  const pool = stocks.filter(plan.pool);
  const picked = pickDiversified(pool, plan.n, plan.key, (s) => s.sector ?? "不明");
  const notes: string[] = [`選び方: ${plan.why}。同じ業種は${MAX_PER_SECTOR}銘柄まで。比率は均等。`];
  if (picked.length < plan.n) notes.push(`条件を満たす銘柄が少なく、${picked.length}銘柄になりました(目標${plan.n}銘柄)。`);
  const w = picked.length ? 1 / picked.length : 0;
  return {
    holdings: picked.map((s) => ({
      kind: "stock" as const, id: s.code, name: s.name, tag: s.sector ?? "-", weight: w,
      price: s.metrics.price, unit: 100, yield: s.metrics.yield, dps: s.metrics.ttm_dividend || null,
      reasons: stockReasons(s, type), size: s.size, style: s.style, score: s.signal.score, nocut: s.metrics.nocut_years,
    })),
    notes,
  };
}

// ---- 米国ETF ----

type EtfPick = "stable" | "return" | "yield" | "cost";
interface UsSlot { group: string; weight: number; n: number; pick: EtfPick; role: string }

/** 型ごとの、グループの配分(合計100)。守りの債券・金を、型によって増減する */
const US_PLANS: Record<PortfolioType, UsSlot[]> = {
  stable: [
    { group: "増配・配当成長", weight: 35, n: 2, pick: "stable", role: "中心(増配)" },
    { group: "高配当", weight: 25, n: 1, pick: "stable", role: "中心(高配当)" },
    { group: "債券・優先株", weight: 25, n: 1, pick: "stable", role: "守り(債券)" },
    { group: "金(ゴールド)", weight: 15, n: 1, pick: "cost", role: "守り(金)" },
  ],
  balanced: [
    { group: "高配当", weight: 30, n: 1, pick: "return", role: "中心(高配当)" },
    { group: "増配・配当成長", weight: 30, n: 2, pick: "return", role: "中心(増配)" },
    { group: "海外高配当", weight: 10, n: 1, pick: "return", role: "分散(海外)" },
    { group: "不動産(REIT)", weight: 10, n: 1, pick: "return", role: "分散(不動産)" },
    { group: "債券・優先株", weight: 15, n: 1, pick: "stable", role: "守り(債券)" },
    { group: "金(ゴールド)", weight: 5, n: 1, pick: "cost", role: "守り(金)" },
  ],
  yield: [
    { group: "高配当", weight: 30, n: 1, pick: "yield", role: "中心(高配当)" },
    { group: "カバードコール・インカム", weight: 30, n: 2, pick: "yield", role: "高利回り(オプション)" },
    { group: "不動産(REIT)", weight: 15, n: 1, pick: "yield", role: "高利回り(不動産)" },
    { group: "海外高配当", weight: 10, n: 1, pick: "yield", role: "分散(海外)" },
    { group: "債券・優先株", weight: 15, n: 1, pick: "yield", role: "守り(債券)" },
  ],
};

/** ETFを選ぶときの共通の条件。純資産が小さい・分配が減った・5年の最大下落が大きいものは外す(金は、分配がなく値動きが大きいので、下落の条件を外す) */
const US_MIN_AUM = 3e9;   // 純資産30億ドル
const US_MAX_DD: Record<PortfolioType, number> = { stable: -30, balanced: -40, yield: -45 };

function etfEligible(e: Etf, type: PortfolioType, slot: UsSlot): boolean {
  const m = e.metrics;
  if (m.aum != null && m.aum < US_MIN_AUM) return false;
  if (slot.pick === "cost") return true;   // 金
  if (m.max_drawdown_5y != null && m.max_drawdown_5y < US_MAX_DD[type]) return false;
  if (type !== "balanced" && m.nocut_years < 1) return false;   // 直近で分配が減っていないもの(バランスは、新しいETFも許す)
  return true;
}

function etfKey(e: Etf, pick: EtfPick): number {
  const m = e.metrics;
  switch (pick) {
    case "stable": return -(m.volatility ?? 99) + Math.min(m.nocut_years, 15) * 0.05;   // 値動きが小さい順(同程度なら、分配の減らない年数が長い順)
    case "return": return m.ret_5y ?? -99;
    case "yield": return m.yield ?? -99;
    case "cost": return -(m.expense_ratio ?? 99);
  }
}

function etfReasons(e: Etf, slot: UsSlot): string[] {
  const m = e.metrics;
  const r: string[] = [slot.role];
  if (m.yield != null) r.push(`利回り${m.yield.toFixed(2)}%`);
  if (m.nocut_years >= 1) r.push(`分配の減らない${m.nocut_years}年`);
  if (m.expense_ratio != null) r.push(`経費率${m.expense_ratio}%`);
  if (m.ret_5y != null) r.push(`5年リターン${m.ret_5y >= 0 ? "+" : ""}${m.ret_5y}%/年`);
  if (m.volatility != null) r.push(`変動${m.volatility.toFixed(0)}%`);
  if ((m.to_buy_pct ?? 1) <= 0 && m.nocut_years >= 1) r.push("目安利回り以上");
  return r;
}

/** 米国ETFのポートフォリオ。グループごとの配分を決めて、各グループから、型に合うETFを選ぶ */
export function buildUsPortfolio(etfs: Etf[], type: PortfolioType): Portfolio {
  const notes: string[] = ["選び方: グループごとの配分(守り・中心・分散)を決めて、各グループで、型に合うETFを選びます。"];
  const slots: { slot: UsSlot; picks: Etf[] }[] = [];
  for (const slot of US_PLANS[type]) {
    const pool = etfs.filter((e) => e.group === slot.group && etfEligible(e, type, slot));
    const picks = [...pool].sort((a, b) => etfKey(b, slot.pick) - etfKey(a, slot.pick)).slice(0, slot.n);
    if (!picks.length) { notes.push(`「${slot.group}」は、条件を満たすETFがなく、除きました。`); continue; }
    slots.push({ slot, picks });
  }
  const total = slots.reduce((a, s) => a + s.slot.weight, 0);
  const holdings: Holding[] = [];
  for (const { slot, picks } of slots) {
    for (const e of picks) {
      const m = e.metrics;
      holdings.push({
        kind: "etf", id: e.symbol, name: e.name, tag: e.group, role: slot.role,
        weight: total ? slot.weight / total / picks.length : 0,
        price: m.price, unit: 1, yield: m.yield, dps: m.ttm_dividend,
        reasons: etfReasons(e, slot), expense: m.expense_ratio, ret5: m.ret_5y,
      });
    }
  }
  return { holdings, notes };
}

export function buildPortfolio(market: Market, type: PortfolioType, stocks: Stock[], etfs: EtfDataset | null): Portfolio | null {
  if (market === "jp") return buildJpPortfolio(stocks, type);
  return etfs ? buildUsPortfolio(etfs.etfs, type) : null;
}

// ---- 投資額 → 株数・配当 ----

/** 日本の配当にかかる税(所得税+復興特別所得税+住民税) */
export const JP_TAX = 0.20315;
/** 米国ETFの分配は、米国で10%引かれたあとに、日本の税がかかる(概算。確定申告の外国税額控除は考えない) */
export const US_TAX_EFFECTIVE = 1 - (1 - 0.10) * (1 - JP_TAX);

export interface SizedHolding {
  holding: Holding;
  /** 買う株数(口数)。売買単位の倍数 */
  shares: number;
  /** 現在の株価(円) */
  priceYen: number | null;
  /** 買う金額(円) */
  cost: number;
  /** 年間配当(円。税引前) */
  dividend: number;
}

export interface Sizing {
  items: SizedHolding[];
  invested: number;
  cash: number;
  /** 年間配当(税引前・税引後。円) */
  dividend: number;
  dividendAfterTax: number;
  /** 投資した金額に対する利回り(%) */
  yieldOnCost: number | null;
}

/** 投資額(円)を比率で分けて、買える株数を出す(端数は、現金として残す)。fx は、1ドルが何円か(ETFだけ使う) */
export function sizePortfolio(p: Portfolio, amount: number, fx: number | null): Sizing {
  const rateOf = (h: Holding) => (h.kind === "etf" ? fx : 1);
  const priceYenOf = (h: Holding) => (h.price != null && rateOf(h) != null ? h.price * (rateOf(h) as number) : null);
  const lotYen = p.holdings.map((h) => { const y = priceYenOf(h); return y != null ? y * h.unit : null; });
  // まず、目標の金額を超えない範囲で、買える単位数を出す
  const lots = p.holdings.map((h, i) => (lotYen[i] ? Math.floor((amount * h.weight) / (lotYen[i] as number)) : 0));
  // 残りの現金で、目標との差が、いちばん縮まるものから、もう1単位ずつ買い足す(100株単位だと、端数が大きいため)
  let cash = amount - lots.reduce((a, n, i) => a + n * (lotYen[i] ?? 0), 0);
  for (;;) {
    let best = -1, gain = 0;
    p.holdings.forEach((h, i) => {
      const lot = lotYen[i];
      if (!lot || lot > cash) return;
      const target = amount * h.weight, now = lots[i] * lot;
      const g = Math.abs(target - now) - Math.abs(target - now - lot);
      if (g > gain) { gain = g; best = i; }
    });
    if (best < 0) break;
    lots[best] += 1; cash -= lotYen[best] as number;
  }
  const items: SizedHolding[] = p.holdings.map((h, i) => {
    const priceYen = priceYenOf(h);
    const shares = lots[i] * h.unit;
    const cost = priceYen != null ? shares * priceYen : 0;
    const dividend = h.dps != null && rateOf(h) != null ? shares * h.dps * (rateOf(h) as number) : 0;
    return { holding: h, shares, priceYen, cost, dividend };
  });
  const invested = items.reduce((a, i) => a + i.cost, 0);
  let dividend = 0, after = 0;
  for (const i of items) {
    dividend += i.dividend;
    after += i.dividend * (1 - (i.holding.kind === "etf" ? US_TAX_EFFECTIVE : JP_TAX));
  }
  return { items, invested, cash: Math.max(0, amount - invested), dividend, dividendAfterTax: after, yieldOnCost: invested > 0 ? (dividend / invested) * 100 : null };
}

// ---- 全体の指標 ----

export interface Share { label: string; weight: number }
export interface Summary {
  /** 比率で加重した、平均利回り(%) */
  avgYield: number | null;
  avgNocut: number | null;
  avgScore: number | null;
  avgExpense: number | null;
  avgRet5: number | null;
  count: number;
  /** 日本株: 業種・規模・景気区分。ETF: グループ・役割 */
  byTag: Share[];
  bySize: Share[];
  byStyle: Share[];
}

function shares(items: Holding[], label: (h: Holding) => string | null | undefined): Share[] {
  const m = new Map<string, number>();
  for (const h of items) {
    const l = label(h);
    if (l) m.set(l, (m.get(l) ?? 0) + h.weight);
  }
  return [...m.entries()].map(([label, weight]) => ({ label, weight })).sort((a, b) => b.weight - a.weight);
}

/** 値がある項目だけで、比率を取り直した加重平均 */
function wavg(items: Holding[], v: (h: Holding) => number | null | undefined): number | null {
  let sw = 0, s = 0;
  for (const h of items) {
    const x = v(h);
    if (x == null) continue;
    sw += h.weight; s += h.weight * x;
  }
  return sw > 0 ? s / sw : null;
}

export function summarize(p: Portfolio): Summary {
  const hs = p.holdings;
  return {
    avgYield: wavg(hs, (h) => h.yield),
    avgNocut: wavg(hs, (h) => h.nocut),
    avgScore: wavg(hs, (h) => h.score),
    avgExpense: wavg(hs, (h) => h.expense),
    avgRet5: wavg(hs, (h) => h.ret5),
    count: hs.length,
    byTag: shares(hs, (h) => h.tag),
    bySize: shares(hs, (h) => h.size),
    byStyle: shares(hs, (h) => h.style),
  };
}

// ---- 画面の設定(日本株/ETF・型・投資額) ----

export interface PortfolioPrefs { market: Market; type: PortfolioType; /** 投資額(円) */ amount: number }
export const PORTFOLIO_PREFS_KEY = "portfolio-prefs-v1";
export const defaultPortfolioPrefs: PortfolioPrefs = { market: "jp", type: "balanced", amount: 3_000_000 };
export const MAX_AMOUNT = 10_000_000_000;   // 100億円。これを超える入力は、上限に丸める

/** 保存された値(信用できない)を検証して、PortfolioPrefs にする */
export function normalizePortfolioPrefs(raw: unknown): PortfolioPrefs {
  const d = defaultPortfolioPrefs;
  if (typeof raw !== "object" || raw === null) return d;
  const r = raw as Record<string, unknown>;
  const amount = typeof r.amount === "number" && Number.isFinite(r.amount) && r.amount > 0 ? Math.min(Math.round(r.amount), MAX_AMOUNT) : d.amount;
  return {
    market: r.market === "us" ? "us" : "jp",
    type: r.type === "stable" || r.type === "yield" ? r.type : "balanced",
    amount,
  };
}
