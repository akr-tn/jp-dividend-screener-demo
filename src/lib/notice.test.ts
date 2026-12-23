import { describe, expect, it } from "vitest";
import { countNew, filterEvents, type NoticeData, type NoticeEvent } from "./notice";

const ev = (code: string, kind: NoticeEvent["kind"]): NoticeEvent => ({ code, name: "x", kind });
const ALL = new Set<NoticeEvent["kind"]>(["buy", "target", "warning", "label", "risk", "cut"]);

describe("通知の絞り込み", () => {
  const events = [ev("1", "buy"), ev("2", "warning"), ev("3", "label"), ev("1", "target")];
  it("自分の銘柄だけ・すべて", () => {
    const mine = new Set(["1", "3"]);
    expect(filterEvents(events, "mine", mine, ALL).map((e) => e.code)).toEqual(["1", "3", "1"]);
    expect(filterEvents(events, "all", mine, ALL)).toHaveLength(4);
  });
  it("種類で絞る", () => {
    expect(filterEvents(events, "all", new Set(), new Set(["warning"]))).toHaveLength(1);
    expect(filterEvents(events, "all", new Set(), new Set())).toHaveLength(0);
  });
});

describe("新着の数", () => {
  const data: NoticeData = { runs: [{ at: "t2", prev_at: "t1", events: [ev("1", "buy"), ev("1", "label"), ev("2", "warning"), ev("3", "target")] }, { at: "t1", prev_at: null, events: [ev("1", "buy")] }] };
  it("最新の更新の、自分の銘柄の、良い知らせと警告だけ数える(判定の変化は数えない)", () => {
    expect(countNew(data, new Set(["1", "2"]))).toBe(2);
    expect(countNew(data, new Set())).toBe(0);
    expect(countNew(null, new Set(["1"]))).toBe(0);
    expect(countNew({ runs: [] }, new Set(["1"]))).toBe(0);
  });
  it("減配リスクは、悪化したときだけ数える(改善は数えない)", () => {
    const d: NoticeData = { runs: [{ at: "t", prev_at: null, events: [{ ...ev("1", "risk"), worse: true }, { ...ev("2", "risk"), worse: false }] }] };
    expect(countNew(d, new Set(["1", "2"]))).toBe(1);
  });
});
