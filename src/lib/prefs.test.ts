import { describe, expect, it } from "vitest";
import { normalizePrefs, type ListPrefs } from "./prefs";
import { defaultFilters, type SortKey } from "./stocks";
import { defaultWatchSort } from "./watch";

const fallback: ListPrefs = { view: "all", layout: "simple", board: false, boardUnit: "d", boardTheme: "light", filters: defaultFilters, sortKey: "score", sortDir: -1, watchSort: defaultWatchSort, divBasis: "actual" };
const isKey = (k: string): k is SortKey => ["score", "yield", "inc"].includes(k);

describe("normalizePrefs", () => {
  it("keeps valid saved values", () => {
    const saved = {
      sortKey: "yield", sortDir: 1,
      filters: { query: "ト", minYield: 3.5, minNocut: 10, minCap: 300, onlyBuy: true, onlyFav: false, onlyHeld: true, onlyQuality: true, size: "大型", style: "景気敏感" },
    };
    const p = normalizePrefs(saved, fallback, isKey);
    expect(p).toMatchObject({ sortKey: "yield", sortDir: 1 });
    expect(p.filters).toMatchObject({ query: "ト", minYield: 3.5, minNocut: 10, minCap: 300, onlyBuy: true, size: "大型", style: "景気敏感" });
    expect(p.filters.onlyQuality).toBe(true);           // 「優良のみ」も、残す
    expect(p.filters.onlyHeld).toBe(true);              // 「保有のみ」も、残す
  });

  it("市場・決算月・決算発表の絞り込みを、読み込む。範囲外の値は、初期値に戻す", () => {
    expect(normalizePrefs({ filters: { sector: "銀行業" } }, fallback, isKey).filters.sector).toBe("銀行業");
    expect(normalizePrefs({ filters: { sector: 5 } }, fallback, isKey).filters.sector).toBe("");
    expect(normalizePrefs({ filters: { sector: "あ".repeat(41) } }, fallback, isKey).filters.sector).toBe("");
    const ok = normalizePrefs({ filters: { market: "グロース", fyMonth: 9, earnDays: 14 } }, fallback, isKey).filters;
    expect(ok).toMatchObject({ market: "グロース", fyMonth: 9, earnDays: 14 });
    const bad = normalizePrefs({ filters: { market: "東証", fyMonth: 13, earnDays: -5 } }, fallback, isKey).filters;
    expect(bad).toMatchObject({ market: "", fyMonth: 0, earnDays: 0 });
    expect(normalizePrefs({ filters: { fyMonth: 3.5, earnDays: "7" } }, fallback, isKey).filters).toMatchObject({ fyMonth: 0, earnDays: 0 });
  });

  it("配当の基準(実績・予想)を、読み込む。値が合わなければ、初期値(実績)に戻す", () => {
    expect(normalizePrefs({ divBasis: "forecast" }, fallback, isKey).divBasis).toBe("forecast");
    expect(normalizePrefs({ divBasis: "actual" }, fallback, isKey).divBasis).toBe("actual");
    expect(normalizePrefs({ divBasis: "x" }, fallback, isKey).divBasis).toBe("actual");
    expect(normalizePrefs({}, fallback, isKey).divBasis).toBe("actual");   // 以前の保存(この項目がない)も、実績
  });

  it("falls back for anything that is not a usable value", () => {
    expect(normalizePrefs(null, fallback, isKey)).toBe(fallback);
    expect(normalizePrefs("x", fallback, isKey)).toBe(fallback);
    const p = normalizePrefs(
      { view: "zzz", sortKey: "gone", sortDir: 5, filters: { minYield: -1, onlyBuy: "yes", size: "超大型", style: 3 } },
      fallback, isKey,
    );
    expect(p).toEqual({ ...fallback, filters: { ...defaultFilters } });
  });

  it("J-REITのタブ(view: reit)も、残す", () => {
    expect(normalizePrefs({ view: "reit" }, fallback, isKey).view).toBe("reit");
  });

  it("米国ETFのタブ(view: etf)も、残す。知らない値は、すべてに戻す", () => {
    expect(normalizePrefs({ view: "etf" }, fallback, isKey).view).toBe("etf");
    expect(normalizePrefs({ view: "watch" }, fallback, isKey).view).toBe("watch");
    expect(normalizePrefs({ view: "portfolio" }, fallback, isKey).view).toBe("portfolio");
    expect(normalizePrefs({ view: "glossary" }, fallback, isKey).view).toBe("glossary");
    expect(normalizePrefs({ view: "crypto" }, fallback, isKey).view).toBe("all");
  });

  it("layout は full(と、以前の legacy)以外なら simple(かんたん)にする", () => {
    expect(normalizePrefs({ layout: "legacy" }, fallback, isKey).layout).toBe("full");   // 廃止した「従来」は、くわしくにする
    expect(normalizePrefs({ layout: "full" }, fallback, isKey).layout).toBe("full");
    expect(normalizePrefs({ layout: "zzz" }, fallback, isKey).layout).toBe("simple");
    expect(normalizePrefs({ view: "quality" }, fallback, isKey).layout).toBe("simple");   // 以前の保存データ(layout なし)
  });

  it("以前の「優良銘柄」タブ(view: quality)で保存した人は、「優良のみ」にする", () => {
    expect(normalizePrefs({ view: "quality" }, fallback, isKey).filters.onlyQuality).toBe(true);
    expect(normalizePrefs({ view: "all" }, fallback, isKey).filters.onlyQuality).toBe(false);
  });

  it("ウォッチタブの並び順も、残す。以前の保存データ(なし)や、知らない値は、初期の並び(○の多い順)にする", () => {
    expect(normalizePrefs({ watchSort: { key: "yield", dir: 1 } }, fallback, isKey).watchSort).toEqual({ key: "yield", dir: 1 });
    expect(normalizePrefs({ watchSort: { key: "total", dir: -1 } }, fallback, isKey).watchSort).toEqual({ key: "total", dir: -1 });
    expect(normalizePrefs({}, fallback, isKey).watchSort).toEqual(defaultWatchSort);
    expect(normalizePrefs({ watchSort: { key: "zzz", dir: 7 } }, fallback, isKey).watchSort).toEqual(defaultWatchSort);
    expect(normalizePrefs({ watchSort: "x" }, fallback, isKey).watchSort).toEqual(defaultWatchSort);
  });
});

describe("絞り込みのリセット", () => {
  it("初期値なら変更0、変えた項目の数だけ数える(検索の文字も1つ)", async () => {
    const { changedFilterCount } = await import("./stocks");
    expect(changedFilterCount(defaultFilters)).toBe(0);
    expect(changedFilterCount({ ...defaultFilters, minYield: 3, onlyQuality: true, query: "積水" })).toBe(3);
    expect(changedFilterCount({ ...defaultFilters, market: "プライム", size: "大型", minPass: 7 })).toBe(3);
  });
});
