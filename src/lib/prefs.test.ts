import { describe, expect, it } from "vitest";
import { normalizePrefs, type ListPrefs } from "./prefs";
import { defaultFilters, type SortKey } from "./stocks";

const fallback: ListPrefs = { view: "all", layout: "simple", filters: defaultFilters, sortKey: "score", sortDir: -1 };
const isKey = (k: string): k is SortKey => ["score", "yield", "inc"].includes(k);

describe("normalizePrefs", () => {
  it("keeps valid saved values", () => {
    const saved = {
      view: "quality", sortKey: "yield", sortDir: 1,
      filters: { query: "ト", minYield: 3.5, minNocut: 10, minCap: 300, onlyBuy: true, onlyFav: false, onlyQuality: true, size: "大型", style: "景気敏感" },
    };
    const p = normalizePrefs(saved, fallback, isKey);
    expect(p).toMatchObject({ view: "quality", sortKey: "yield", sortDir: 1 });
    expect(p.filters).toMatchObject({ query: "ト", minYield: 3.5, minNocut: 10, minCap: 300, onlyBuy: true, size: "大型", style: "景気敏感" });
    expect(p.filters.onlyQuality).toBe(false);          // 優良タブかどうかは view から決まる
  });

  it("falls back for anything that is not a usable value", () => {
    expect(normalizePrefs(null, fallback, isKey)).toBe(fallback);
    expect(normalizePrefs("x", fallback, isKey)).toBe(fallback);
    const p = normalizePrefs(
      { view: "zzz", sortKey: "gone", sortDir: 5, filters: { minYield: -1, onlyBuy: "yes", size: "超大型", style: 3 } },
      fallback, isKey,
    );
    expect(p).toEqual({ ...fallback, filters: { ...defaultFilters, onlyQuality: false } });
  });

  it("layout は full(と、以前の legacy)以外なら simple(かんたん)にする", () => {
    expect(normalizePrefs({ layout: "legacy" }, fallback, isKey).layout).toBe("full");   // 廃止した「従来」は、くわしくにする
    expect(normalizePrefs({ layout: "full" }, fallback, isKey).layout).toBe("full");
    expect(normalizePrefs({ layout: "zzz" }, fallback, isKey).layout).toBe("simple");
    expect(normalizePrefs({ view: "quality" }, fallback, isKey).layout).toBe("simple");   // 以前の保存データ(layout なし)
  });
});
