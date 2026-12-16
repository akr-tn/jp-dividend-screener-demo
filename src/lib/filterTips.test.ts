import { describe, expect, it } from "vitest";
import type { QualityCriteria } from "../types";
import { TIP_BUY, tipHeld, tipQuality } from "./filterTips";

const c: QualityCriteria = { min_nocut_years: 10, min_increase_years: 0, min_yield: 3, max_payout: 50, min_roe: 10, min_market_cap_oku: 1000, min_turnover_man: 10000 };

describe("絞り込みの吹き出し", () => {
  it("優良: 設定の基準の数字が、そのまま入る(連続増配を問わないときは、そう書く)", () => {
    const t = tipQuality(c);
    for (const w of ["非減配10年以上", "連続増配は問いません", "利回り3%以上", "配当性向50%以下", "ROE10%以上", "時価総額1000億円以上", "売買代金10000万円以上", "警告"]) expect(t).toContain(w);
    expect(tipQuality({ ...c, min_increase_years: 5 })).toContain("連続増配5年以上");
  });
  it("優良: 設定が読めないときも、基準の場所を案内する", () => {
    expect(tipQuality()).toContain("優良銘柄の基準");
  });
  it("候補以上: 70点・500億円(pipeline/scoring.py と同じ値)", () => {
    expect(TIP_BUY).toContain("70点");
    expect(TIP_BUY).toContain("500億円");
  });
  it("保有: 保有がないときは、読み込み方を案内する", () => {
    expect(tipHeld(0)).toContain("CSVを読み込む");
    expect(tipHeld(3)).toContain("保有している日本株");
  });
});
