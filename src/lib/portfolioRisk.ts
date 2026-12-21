import type { HoldingsSummary, Position } from "./holdings";

/** 集中リスクの1項目。level: strong=強い注意 / warn=注意 / info=参考 */
export interface ConcItem { id: string; level: "strong" | "warn" | "info"; text: string }

/** 目安の線。単一銘柄・上位3銘柄・業種・配当の依存・減配リスク「高」の比率 */
export const CONC = { top1Warn: 0.2, top1Strong: 0.35, top3: 0.6, group: 0.4, divShare: 0.3, highRisk: 0.1, fewCount: 5 } as const;

const pct = (x: number) => `${(x * 100).toFixed(0)}%`;
const names = (ps: Position[], n = 3) => ps.slice(0, n).map((p) => p.name).join("・") + (ps.length > n ? ` ほか${ps.length - n}銘柄` : "");

/**
 * 保有の、集中リスク(1つに偏りすぎていないか)を、決まった線で見つける。評価額が出せない銘柄は、数えない。
 * 偏りは、悪いとは限らない(高配当に絞るのは、意図したことでもある)。「気づく」ための目安で、投資の助言ではない。
 */
export function concentration(ps: Position[]): ConcItem[] {
  const valued = ps.filter((p) => p.value != null && p.value > 0).sort((a, b) => (b.value as number) - (a.value as number));
  const total = valued.reduce((a, p) => a + (p.value as number), 0);
  if (!valued.length || total <= 0) return [];
  const out: ConcItem[] = [];
  const share = (p: Position) => (p.value as number) / total;

  const top = valued[0];
  if (valued.length >= 2 && share(top) >= CONC.top1Warn) {
    out.push({ id: "top1", level: share(top) >= CONC.top1Strong ? "strong" : "warn", text: `1銘柄(${top.name})が、評価額の${pct(share(top))}を占めています` });
  }
  if (valued.length >= 4) {
    const t3 = valued.slice(0, 3).reduce((a, p) => a + share(p), 0);
    if (t3 >= CONC.top3) out.push({ id: "top3", level: "warn", text: `上位3銘柄(${names(valued, 3)})で、評価額の${pct(t3)}を占めています` });
  }
  const groups = new Map<string, number>();
  for (const p of valued) if (p.group && p.group !== "不明") groups.set(p.group, (groups.get(p.group) ?? 0) + share(p));
  const [g, gs] = [...groups.entries()].sort((a, b) => b[1] - a[1])[0] ?? [null, 0];
  if (g && gs >= CONC.group && groups.size >= 2) out.push({ id: "group", level: "warn", text: `「${g}」が、評価額の${pct(gs)}を占めています(業種・グループの偏り)` });

  const withDiv = valued.filter((p) => p.dividend != null && p.dividend > 0).sort((a, b) => (b.dividend as number) - (a.dividend as number));
  const divTotal = withDiv.reduce((a, p) => a + (p.dividend as number), 0);
  if (withDiv.length >= 2 && divTotal > 0 && (withDiv[0].dividend as number) / divTotal >= CONC.divShare) {
    out.push({ id: "div", level: "warn", text: `配当の${pct((withDiv[0].dividend as number) / divTotal)}を、1銘柄(${withDiv[0].name})に頼っています(その銘柄が減配すると、配当の総額が大きく減ります)` });
  }

  const high = valued.filter((p) => p.stock?.cut_risk?.level === "高");
  if (high.length) {
    const hs = high.reduce((a, p) => a + share(p), 0);
    out.push({ id: "cutrisk", level: hs >= CONC.highRisk ? "warn" : "info", text: `減配リスクが「高」の銘柄: ${names(high)}(評価額の${pct(hs)})` });
  }
  if (valued.length < CONC.fewCount) out.push({ id: "few", level: "info", text: `銘柄数が${valued.length}と少なめです(1銘柄の影響が大きくなります)` });

  const rank = { strong: 0, warn: 1, info: 2 } as const;
  return out.sort((a, b) => rank[a.level] - rank[b.level]);
}

export interface TargetProgress {
  /** 達成率(%。100を超えてもよい) */
  pct: number;
  /** 目標までの、年間配当(税引後・円)の不足。達成済みなら 0 */
  remain: number;
  /** いまの、税引後の利回りのまま、不足を埋めるのに要る、追加の投資額(円)。利回りが出せない・達成済みなら null */
  need: number | null;
}

/** 年間配当(税引後)の目標に対する、進み具合。配当のデータがある銘柄の、税引後の利回りで、追加の投資額を見積もる */
export function targetProgress(sum: Pick<HoldingsSummary, "dividendAfterTax" | "value" | "coverage">, target: number): TargetProgress | null {
  if (!(target > 0)) return null;
  const remain = Math.max(0, target - sum.dividendAfterTax);
  const divValue = sum.value * sum.coverage;
  const y = divValue > 0 ? sum.dividendAfterTax / divValue : 0;
  return { pct: (sum.dividendAfterTax / target) * 100, remain, need: remain > 0 && y > 0 ? remain / y : null };
}
