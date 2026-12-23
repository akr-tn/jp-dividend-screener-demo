import { describe, expect, it } from "vitest";
import { DISCLAIMER, GUIDE, labelText, regTag, specialNote, tierOf, waitingReasons } from "./wording";
import type { Label, Signal } from "../types";

describe("画面の言葉", () => {
  it("データ上の判定名は変えず、表示だけ「候補」「注目」にする", () => {
    expect(labelText("買い時")).toBe("候補");
    expect(labelText("検討")).toBe("注目");
    expect(labelText("様子見")).toBe("様子見");
    expect(labelText("見送り")).toBe("見送り");
  });
  it("5段階: 候補(買い時)のうち優良だけが「厳選」になる", () => {
    const t = (label: Label, quality: boolean) => tierOf({ signal: { label }, quality });
    expect(t("買い時", true)).toBe("厳選");
    expect(t("買い時", false)).toBe("候補");
    expect(t("検討", true)).toBe("注目");          // 優良でも、候補に届かなければ厳選にならない
    expect(t("様子見", false)).toBe("様子見");
    expect(t("見送り", true)).toBe("見送り");
  });
  it("条件待ち: 素点は70以上なのに、候補になれなかった銘柄(データ上は検討)", () => {
    const t = (label: Label, raw: number | undefined, quality = false) => tierOf({ signal: { label, raw_score: raw }, quality });
    expect(t("検討", 85)).toBe("条件待ち");
    expect(t("検討", 70)).toBe("条件待ち");
    expect(t("検討", 69)).toBe("注目");
    expect(t("検討", 66, true)).toBe("注目");
    expect(t("検討", undefined)).toBe("注目");        // 素点が、ない古いデータ
    expect(t("買い時", 85, true)).toBe("厳選");        // 候補になれたものは、条件待ちにならない
  });
  it("条件待ちの理由: 止まっている条件を、すべて挙げる", () => {
    const g = { score: 69, label: "検討", raw_score: 85, categories: [], warnings: ["配当性向100%超"],
      gate: { passed: false, favorable: ["PER"], available: ["利回り", "PER", "PBR"], need: 2 },
      size_limit: { limited: true, market_cap: 3e10, min: 5e10 },
      balance_gate: { passed: false, failed: ["成長性"], need: { stability: 50, growth: 40 } },
      reliability: { rate: 0.5, level: "低", key_missing: [], missing: [], na: [], passed: false } } as unknown as Signal;
    const r = waitingReasons(g);
    expect(r).toHaveLength(5);
    expect(r.join("|")).toContain("警告: 配当性向100%超");
    expect(r.join("|")).toContain("割安 1/3、必要 2");
    expect(r.join("|")).toContain("500億円未満");
    expect(waitingReasons({ ...g, warnings: [], gate: { passed: true, favorable: [], available: ["PER"], need: 2 }, size_limit: { limited: false, market_cap: 1, min: 1 },
      balance_gate: undefined, reliability: undefined } as unknown as Signal)).toEqual([]);
  });
  it("特別配当を除いた説明は、除いたときだけ", () => {
    expect(specialNote({ ttm_dividend: 87.5, reg_dividend: null })).toBeNull();
    expect(specialNote({ ttm_dividend: 87.5, reg_dividend: 50, yield_ttm: 4.899 })).toContain("87.5円");
    expect(specialNote({ ttm_dividend: 87.5, reg_dividend: 50, yield_ttm: 4.899 })).toContain("4.90%");
    const doc = { t: "2026-11-06", url: null, plan: 65, extra: [[2026, 40], [2027, 20]] as [number, number][] };
    expect(specialNote({ ttm_dividend: 92, reg_dividend: 45, reg_src: "special", reg_doc: doc })).toContain("(2026年の決算期に40円、2027年の決算期に20円)");
    expect((["special", "count", "lower", "guess"] as const).map((reg_src) => regTag({ ttm_dividend: 92, reg_dividend: 45, reg_src }))).toEqual(["特除", "予想", "予想", "特除(推定)"]);
    expect(regTag({ ttm_dividend: 92, reg_dividend: null })).toBeNull();
  });
  it("条件待ちの理由: 急落に悪化が重なるとき", () => {
    const g = { score: 69, label: "検討", raw_score: 85, categories: [], warnings: [], gate: { passed: true, favorable: [], available: ["PER"], need: 1 }, drop_gate: { limited: true } } as unknown as Signal;
    expect(waitingReasons(g)).toEqual(["株価の急落に、業績や配当の悪化が重なっている"]);
  });
  it("目安の水準は「買い時」とは呼ばない", () => {
    for (const v of Object.values(GUIDE)) expect(v).not.toContain("買い時");
    expect(DISCLAIMER).toContain("値上がり");
  });
});

import { causeBadges } from "./wording";

const base = { yield_cause: null, price_chg_1y: null, div_chg_fy: null, drawdown_3y: null, drop_weak: null } as const;
describe("利回りの背景のバッジ", () => {
  it("どちらでもなければ、出さない", () => {
    expect(causeBadges(base)).toEqual([]);
    expect(causeBadges({ ...base, yield_cause: undefined })).toEqual([]);   // 古いデータ
  });
  it("増配: 配当の増加率を、説明に出す", () => {
    const [b] = causeBadges({ ...base, yield_cause: "increase", div_chg_fy: 12.34 });
    expect(b).toMatchObject({ key: "increase", text: "増配+12%", weak: false });
    expect(b.title).toContain("12.3%");
  });
  it("株価の下落: 業績の悪化の兆候があれば、注意の印(⚠)を付ける", () => {
    const ok = causeBadges({ ...base, yield_cause: "drop", price_chg_1y: -25, drawdown_3y: -40, drop_weak: false })[0];
    expect(ok).toMatchObject({ key: "drop", text: "急落-40%", weak: false });   // 1年と3年の高値からの、悪いほうを出す
    expect(ok.title).toContain("-25.0%");
    expect(ok.title).toContain("不祥事");
    const weak = causeBadges({ ...base, yield_cause: "drop", price_chg_1y: -25, drop_weak: true })[0];
    expect(weak).toMatchObject({ text: "急落-25%⚠", weak: true });
  });
  it("増配しているのに、株価が大きく下がった銘柄は、両方のバッジを出す", () => {
    expect(causeBadges({ ...base, yield_cause: "both", div_chg_fy: 12, price_chg_1y: -30 }).map((b) => b.key)).toEqual(["increase", "drop"]);
  });
});
