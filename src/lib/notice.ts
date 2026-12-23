import type { Label } from "../types";

export type NoticeKind = "buy" | "target" | "warning" | "label" | "risk" | "cut";
export interface NoticeEvent {
  code: string; name: string | null; kind: NoticeKind;
  from?: Label; to?: Label; up?: boolean; warnings?: string[]; yield?: number | null; buy_yield?: number | null;
  /** 減配リスクの変化(kind が risk のとき)。risk_from/risk_to は 低・中・高、worse は危険が増えたか、risk_pts は [前, いま] の危険の点 */
  risk_from?: string; risk_to?: string; worse?: boolean; risk_pts?: [number | null, number | null];
  reason?: string;       // 減配・無配(kind が cut)の理由
  why?: string[];       // なぜ、そうなったか(前回との数字の違い)。古い通知には、ない
}
/** 配当の発表(適時開示)。kind: up=増配・復配 / down=減配・無配 / revise=予想修正 / decide=配当決定 / policy=方針 / other */
export type DisclosureKind = "up" | "down" | "revise" | "decide" | "policy" | "other";
export interface Disclosure { id: string; t: string; code: string; name: string; title: string; kind: DisclosureKind; url: string | null }
export interface DisclosureData { fetched_at: string; items: Disclosure[] }
export const DISCLOSURE_TEXT: Record<DisclosureKind, string> = { up: "増配", down: "減配", revise: "予想修正", decide: "配当決定", policy: "方針", other: "配当" };

/** 配当の発表を、範囲(自分の銘柄/すべて)で絞る */
export function filterDisclosures(items: Disclosure[], scope: "mine" | "all", mine: Set<string>): Disclosure[] {
  return scope === "all" ? items : items.filter((x) => mine.has(x.code));
}

export interface NoticeRun { at: string; prev_at: string | null; events: NoticeEvent[] }
export interface NoticeData { runs: NoticeRun[] }

/** 通知の絞り込み。「自分の銘柄」= ウォッチ・保有・お気に入りのどれか */
export function filterEvents(events: NoticeEvent[], scope: "mine" | "all", mine: Set<string>, kinds: Set<NoticeKind>): NoticeEvent[] {
  return events.filter((e) => kinds.has(e.kind) && (scope === "all" || mine.has(e.code)));
}

/** 画面の「新着」の数: 最新の更新で、自分の銘柄に起きた、良い知らせ(候補への到達・目安利回りへの到達)と警告 */
export function countNew(data: NoticeData | null, mine: Set<string>): number {
  const run = data?.runs[0];
  return run ? run.events.filter((e) => mine.has(e.code) && (e.kind === "cut" || e.kind === "buy" || e.kind === "target" || e.kind === "warning" || (e.kind === "risk" && e.worse))).length : 0;
}

/**
 * ライブ検証(月別・30日ごと)。行 = 記録した月、列 = 30日後・60日後・…。
 * セル = [その月の、集計に使えた日数, のべ件数, 株価の変化%, 配当込み%, 全体との差pt, 減配の割合%, 増配の割合%] か、まだ記録がなければ null。
 */
export type LiveCell = [number, number, number, number, number, number | null, number | null];
export interface LiveMonth { m: string; days: number; cells: Record<string, (LiveCell | null)[]> }
export interface LiveCheck {
  as_of: string; days: number; first: string | null; last: string | null; step: number; steps: number;
  groups: { key: string; name: string }[]; months: LiveMonth[];
}
/** 画面で切り替える4つの値。index = セルの中の位置 */
export const LIVE_METRICS = [
  { key: "ret", label: "株価の変化", index: 2, note: "その月に記録した各日の、30×k日後までの株価の変化(%)を、判定の区分ごとに平均したもの" },
  { key: "tot", label: "配当込み", index: 3, note: "株価の変化に、記録時点の年間配当÷株価 × 経過日数/365 を足した近似(%)" },
  { key: "exc", label: "全体との差", index: 4, note: "同じ日の、全銘柄の平均の変化との差(ポイント)。プラスなら、全体より良かった" },
  { key: "cut", label: "減配の割合", index: 5, note: "直近12か月の配当額が、記録の日より、3%以上、減った銘柄の割合(%)。低いほど、配当が続いた(特別配当や、支払い月のずれの影響を受けます)" },
  { key: "inc", label: "増配の割合", index: 6, note: "直近12か月の配当額が、記録の日より、3%以上、増えた銘柄の割合(%)。高いほど、配当が増えた" },
] as const;
export type LiveMetricKey = (typeof LIVE_METRICS)[number]["key"];

/** セルの値を、表示用の文字にする。記録がなければ "-"。減配・増配の割合は、符号を付けない */
export function liveValue(cell: LiveCell | null | undefined, metric: LiveMetricKey): string {
  if (!cell) return "-";
  const m = LIVE_METRICS.find((x) => x.key === metric)!;
  const v = cell[m.index];
  if (v == null) return "-";
  if (metric === "cut" || metric === "inc") return `${v.toFixed(1)}%`;
  const sign = v > 0 ? "+" : "";
  return metric === "exc" ? `${sign}${v.toFixed(1)}pt` : `${sign}${v.toFixed(1)}%`;
}
/** 良い(true)・悪い(false)・どちらでもない(null)。色づけ用。減配の割合は、0%より大きければ悪い */
export function liveTone(cell: LiveCell | null | undefined, metric: LiveMetricKey): boolean | null {
  if (!cell) return null;
  const v = cell[LIVE_METRICS.find((x) => x.key === metric)!.index];
  if (v == null) return null;
  if (metric === "cut") return v > 0 ? false : true;
  if (metric === "inc") return v > 0 ? true : null;
  return v > 0 ? true : v < 0 ? false : null;
}
