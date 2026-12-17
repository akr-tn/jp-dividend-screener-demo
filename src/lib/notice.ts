import type { Label } from "../types";

export type NoticeKind = "buy" | "target" | "warning" | "label";
export interface NoticeEvent {
  code: string; name: string | null; kind: NoticeKind;
  from?: Label; to?: Label; up?: boolean; warnings?: string[]; yield?: number | null; buy_yield?: number | null;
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
  return run ? run.events.filter((e) => mine.has(e.code) && (e.kind === "buy" || e.kind === "target" || e.kind === "warning")).length : 0;
}
