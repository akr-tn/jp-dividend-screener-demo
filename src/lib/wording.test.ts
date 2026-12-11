import { describe, expect, it } from "vitest";
import { DISCLAIMER, GUIDE, labelText, tierOf } from "./wording";
import type { Label } from "../types";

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
