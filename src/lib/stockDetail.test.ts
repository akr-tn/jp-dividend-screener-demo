import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Stock, StockDetailData } from "../types";
import { clearStockDetailCache, hasInlineDetail, inlineDetail, loadStockDetail } from "./stockDetail";

const detail = (n: number): StockDetailData => ({ annual_dividends: [], yield_history: [["2026-01-31", n]], price_history: [], financials: [], reasons: [] });
const ok = (body: unknown) => ({ ok: true, status: 200, json: async () => body });

describe("詳細データの読み込み(loadStockDetail)", () => {
  beforeEach(() => clearStockDetailCache());
  afterEach(() => vi.unstubAllGlobals());

  it("銘柄ごとのファイルを、更新の有無を確かめて読み、同じ銘柄は、1回だけ読む", async () => {
    const f = vi.fn(async () => ok(detail(1)));
    vi.stubGlobal("fetch", f);
    const [a, b] = await Promise.all([loadStockDetail("7203"), loadStockDetail("7203")]);
    await loadStockDetail("7203");
    expect(a).toBe(b);
    expect(f).toHaveBeenCalledTimes(1);
    expect(f).toHaveBeenCalledWith("data/stock/7203.json", { cache: "no-cache" });
  });

  it("銘柄が違えば、別に読む(285A のように、英字を含むコードも)", async () => {
    const f = vi.fn(async (u: string) => ok(detail(u.includes("285A") ? 2 : 1)));
    vi.stubGlobal("fetch", f);
    expect((await loadStockDetail("7203")).yield_history[0][1]).toBe(1);
    expect((await loadStockDetail("285A")).yield_history[0][1]).toBe(2);
    expect(f).toHaveBeenCalledTimes(2);
  });

  it("失敗(404など)は覚えず、次に開いたとき、やり直せる", async () => {
    const f = vi.fn().mockResolvedValueOnce({ ok: false, status: 404, json: async () => ({}) }).mockResolvedValueOnce(ok(detail(3)));
    vi.stubGlobal("fetch", f);
    await expect(loadStockDetail("1111")).rejects.toThrow("404");
    await Promise.resolve();   // 失敗の後始末(キャッシュから外す)が済むのを待つ
    expect((await loadStockDetail("1111")).yield_history[0][1]).toBe(3);
    expect(f).toHaveBeenCalledTimes(2);
  });

  it("通信できない(fetch が失敗)ときも、覚えない", async () => {
    const f = vi.fn().mockRejectedValueOnce(new TypeError("network")).mockResolvedValueOnce(ok(detail(4)));
    vi.stubGlobal("fetch", f);
    await expect(loadStockDetail("2222")).rejects.toThrow("network");
    await Promise.resolve();
    expect((await loadStockDetail("2222")).yield_history[0][1]).toBe(4);
  });
});

describe("古いデータ(詳細の項目が、一覧の中に入っている)", () => {
  const legacy = {
    code: "1111", signal: { score: 50, reasons: [{ text: "根拠", ok: true }] },
    annual_dividends: [{ year: 2025, dps: 10 }], yield_history: [["2026-01-31", 3]], price_history: [["2026-01-31", 1000]], financials: [], business: "Trading",
  } as unknown as Stock;
  const split = { code: "1111", signal: { score: 50 } } as unknown as Stock;

  it("分ける前か、分けたあとかを、見分ける", () => {
    expect(hasInlineDetail(legacy)).toBe(true);
    expect(hasInlineDetail(split)).toBe(false);
  });
  it("一覧の中の項目を、詳細と同じ形で取り出す(根拠は、signal の中から)", () => {
    const d = inlineDetail(legacy);
    expect(d.reasons).toEqual([{ text: "根拠", ok: true }]);
    expect(d.annual_dividends).toHaveLength(1);
    expect(d.price_history[0][1]).toBe(1000);
    expect(d.business).toBe("Trading");
    expect(d.quarters).toBeUndefined();
  });
});
