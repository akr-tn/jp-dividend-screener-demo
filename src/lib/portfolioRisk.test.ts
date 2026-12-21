import { describe, expect, it } from "vitest";
import type { Position } from "./holdings";
import { concentration, targetProgress } from "./portfolioRisk";

const pos = (name: string, value: number, o: Partial<Position> & { risk?: "低" | "中" | "高" } = {}): Position =>
  ({ key: name, section: "jp", code: name, name, kind: "stock", qty: 1, cost: null, costTotal: null, price: null, value, dividend: o.dividend ?? value * 0.03,
     dividendAfterTax: null, yieldNow: null, yieldCost: null, group: o.group ?? name, size: null, style: null, tier: null, accounts: 1, note: null,
     stock: o.risk ? ({ cut_risk: { level: o.risk, pts: 5, checks: 8 } } as never) : undefined } as unknown as Position);

describe("集中リスク", () => {
  it("偏りのない保有は、何も出さない", () => {
    const ps = [pos("A", 100), pos("B", 100), pos("C", 100), pos("D", 100), pos("E", 100), pos("F", 100)];
    expect(concentration(ps)).toEqual([]);
  });
  it("1銘柄が20%以上で注意、35%以上で強い注意。強い注意が先に並ぶ", () => {
    const warn = concentration([pos("A", 25), pos("B", 25), pos("C", 25), pos("D", 25), pos("E", 25), pos("F", 25), pos("G", 25), pos("H", 25), pos("I", 25), pos("J", 25)].map((p, i) => (i === 0 ? pos("A", 60) : p)));
    expect(warn[0]).toMatchObject({ id: "top1", level: "warn" });
    const strong = concentration([pos("A", 60), pos("B", 20), pos("C", 20), pos("D", 20), pos("E", 20), pos("F", 20)]);
    expect(strong[0]).toMatchObject({ id: "top1", level: "strong" });
  });
  it("上位3銘柄が60%以上(4銘柄以上のとき)", () => {
    const r = concentration([pos("A", 19), pos("B", 19), pos("C", 19), pos("D", 5), pos("E", 5), pos("F", 5), pos("G", 5), pos("H", 5), pos("I", 5), pos("J", 5), pos("K", 5), pos("L", 4), pos("M", 4), pos("N", 4)]);
    expect(r.map((x) => x.id)).not.toContain("top3");     // 57%
    const r2 = concentration([pos("A", 20), pos("B", 20), pos("C", 20), pos("D", 8), pos("E", 8), pos("F", 8), pos("G", 8), pos("H", 8)]);
    expect(r2.map((x) => x.id)).toContain("top3");
  });
  it("同じ業種・グループが40%以上", () => {
    const r = concentration([pos("A", 25, { group: "銀行" }), pos("B", 20, { group: "銀行" }), pos("C", 15), pos("D", 15), pos("E", 15), pos("F", 10)]);
    expect(r.find((x) => x.id === "group")?.text).toContain("銀行");
  });
  it("配当の30%以上を1銘柄に頼る", () => {
    const r = concentration([pos("A", 100, { dividend: 600 }), pos("B", 100, { dividend: 100 }), pos("C", 100, { dividend: 100 }), pos("D", 100, { dividend: 100 }), pos("E", 100, { dividend: 100 })]);
    expect(r.find((x) => x.id === "div")?.text).toContain("A");
  });
  it("減配リスクが高い銘柄: 10%未満は参考、10%以上は注意", () => {
    const base = [pos("B", 100), pos("C", 100), pos("D", 100), pos("E", 100), pos("F", 100), pos("G", 100), pos("H", 100), pos("I", 100), pos("J", 100)];
    expect(concentration([pos("A", 50, { risk: "高" }), ...base]).find((x) => x.id === "cutrisk")?.level).toBe("info");
    expect(concentration([pos("A", 200, { risk: "高" }), ...base]).find((x) => x.id === "cutrisk")?.level).toBe("warn");
  });
  it("銘柄数が少ないと参考を出す。評価額が出せない銘柄は数えない", () => {
    expect(concentration([pos("A", 100), pos("B", 100), pos("C", 0)]).map((x) => x.id)).toContain("few");
    expect(concentration([])).toEqual([]);
  });
});

describe("目標配当の進み具合", () => {
  const sum = { dividendAfterTax: 200_000, value: 10_000_000, coverage: 1 };
  it("達成率・不足・追加の投資額(税引後の利回りのまま)", () => {
    const r = targetProgress(sum, 500_000)!;
    expect(r.pct).toBeCloseTo(40); expect(r.remain).toBe(300_000);
    expect(r.need).toBeCloseTo(15_000_000);     // 税引後の利回り2% → 30万円を埋めるのに1500万円
  });
  it("配当のある銘柄の評価額(coverage)だけで利回りを出す", () => {
    expect(targetProgress({ dividendAfterTax: 200_000, value: 10_000_000, coverage: 0.5 }, 500_000)!.need).toBeCloseTo(7_500_000);
  });
  it("達成済みは、不足0・追加なし。目標が未設定・0なら null", () => {
    expect(targetProgress(sum, 100_000)).toMatchObject({ remain: 0, need: null });
    expect(targetProgress(sum, 0)).toBeNull();
  });
});
