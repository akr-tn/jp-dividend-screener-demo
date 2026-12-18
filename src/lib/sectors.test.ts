import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { sectorOptions, withCurrentSector } from "./sectors";

const st = (sector: string | null) => ({ sector }) as unknown as Stock;

describe("業種の選択肢", () => {
  it("名前ごとの銘柄数を数え、五十音順に並べる。業種がない銘柄は数えない", () => {
    const o = sectorOptions([st("食料品"), st("銀行業"), st("銀行業"), st(null), st("電気機器")]);
    expect(o).toEqual([{ name: "銀行業", count: 2 }, { name: "食料品", count: 1 }, { name: "電気機器", count: 1 }]);
    expect(sectorOptions([])).toEqual([]);
  });
  it("選んでいる業種が、データにない名前でも、選択肢の末尾に足して、選択が消えないようにする", () => {
    const base = [{ name: "銀行業", count: 2 }];
    expect(withCurrentSector(base, "銀行業")).toBe(base);
    expect(withCurrentSector(base, "")).toBe(base);
    expect(withCurrentSector(base, "鉱業")).toEqual([...base, { name: "鉱業", count: 0 }]);
  });
});
