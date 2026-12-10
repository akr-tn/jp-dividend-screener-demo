import { describe, expect, it } from "vitest";
import type { QualityCriteria } from "../../types";
import { buildGlossary, filterGlossary } from "./glossaryData";

const criteria: QualityCriteria = { min_nocut_years: 10, min_increase_years: 0, min_yield: 3, max_payout: 50, min_roe: 10, min_market_cap_oku: 1000, min_turnover_man: 10000 };
const text = (c: QualityCriteria) => buildGlossary(c).flatMap((s) => s.terms.flatMap((t) => [t.name, t.summary, ...t.body])).join("\n");

describe("buildGlossary", () => {
  it("分類・項目のIDが重複せず、どの項目にも一言と本文がある", () => {
    const secs = buildGlossary(criteria);
    expect(new Set(secs.map((s) => s.id)).size).toBe(secs.length);
    const terms = secs.flatMap((s) => s.terms);
    expect(new Set(terms.map((t) => t.id)).size).toBe(terms.length);
    for (const t of terms) {
      expect(t.name.length, t.id).toBeGreaterThan(0);
      expect(t.summary.length, t.id).toBeGreaterThan(5);
      expect(t.body.length, t.id).toBeGreaterThan(0);
    }
  });
  it("画面にある主な指標が、すべて載っている", () => {
    const names = text(criteria);
    for (const w of ["配当利回り", "利回り偏差値", "目安利回り", "目安株価", "配当性向", "非減配", "連続増配", "PER", "PBR", "ROE", "営業利益率", "EPS", "自己資本比率", "流動比率",
      "フリーCF", "RSI", "200日移動平均", "時価総額", "規模区分", "景気区分", "総合スコア", "警告", "優良", "急落", "チェックリスト", "分配金なし", "経費率", "円表示"]) {
      expect(names, w).toContain(w);
    }
  });
  it("優良の基準は、渡された値のとおりに出る(基準を変えても、説明が古くならない)", () => {
    const a = text(criteria);
    expect(a).toContain("非減配10年以上");
    expect(a).toContain("配当性向50%以下");
    expect(a).toContain("時価総額1,000億円以上");
    expect(a).toContain("1日の平均売買代金1億円以上");
    const b = text({ ...criteria, min_nocut_years: 7, max_payout: 60, min_increase_years: 3, min_turnover_man: 5000, min_market_cap_oku: 300 });
    expect(b).toContain("非減配7年以上・連続増配3年以上");
    expect(b).toContain("配当性向60%以下");
    expect(b).toContain("売買代金5000万円以上");
    expect(b).toContain("時価総額300億円以上");
  });
});

describe("filterGlossary", () => {
  const secs = buildGlossary(criteria);
  const ids = (q: string) => filterGlossary(secs, q).flatMap((s) => s.terms.map((t) => t.id));
  it("空の検索では、すべて", () => expect(filterGlossary(secs, "  ")).toBe(secs));
  it("名前・別名・本文で見つかり、大文字小文字は区別しない", () => {
    expect(ids("per")).toContain("per");
    expect(ids("買い時利回り")).toContain("buy-yield");        // 別名
    expect(ids("200日")).toContain("ma200");
  });
  it("空白で区切ると、すべての語を含むものだけ", () => {
    const both = ids("配当 カバー");
    expect(both).toContain("fcf-cover");
    expect(both.length).toBeLessThan(ids("配当").length);
  });
  it("当てはまるものがなければ、空", () => expect(filterGlossary(secs, "zzzz")).toEqual([]));
});
