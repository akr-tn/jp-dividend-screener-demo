import { afterEach, describe, expect, it, vi } from "vitest";
import { fromFile, loadEtfYield, toPoints } from "./yieldData";

afterEach(() => vi.unstubAllGlobals());

describe("toPoints / fromFile", () => {
  it("日付の列と値の列を、(日付, 値)の列にする。足りない分は捨てる", () => {
    expect(toPoints(["2026-01-02", "2026-01-05"], [1, 2])).toEqual([["2026-01-02", 1], ["2026-01-05", 2]]);
    expect(toPoints(["a", "b", "c"], [1, 2])).toEqual([["a", 1], ["b", 2]]);
    expect(toPoints(undefined, [1])).toEqual([]);
  });
  it("円建ての日付は、ふつうはドル建てと共通。違うときだけ dj を使う", () => {
    expect(fromFile({ d: ["x", "y"], u: [1, 2], j: [3, 4] })).toEqual({ base: [["x", 1], ["y", 2]], jpy: [["x", 3], ["y", 4]] });
    expect(fromFile({ d: ["x", "y"], u: [1, 2], dj: ["y"], j: [4] }).jpy).toEqual([["y", 4]]);
    expect(fromFile({ d: ["x"], u: [1] }).jpy).toEqual([]);
  });
});

describe("loadEtfYield", () => {
  it("銘柄ごとのファイルを読み、同じ銘柄は1回だけ読む", async () => {
    const f = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ d: ["2026-01-02"], u: [4.1], j: [4.0] }) });
    vi.stubGlobal("fetch", f);
    const a = await loadEtfYield("VYM");
    await loadEtfYield("VYM");
    expect(f).toHaveBeenCalledTimes(1);
    expect(f.mock.calls[0][0]).toBe("data/etf-yield/VYM.json");
    expect(a).toEqual({ base: [["2026-01-02", 4.1]], jpy: [["2026-01-02", 4.0]] });
  });
  it("読めなかったときは、覚えない(次に、やり直せる)", async () => {
    const f = vi.fn().mockResolvedValue({ ok: false, status: 404 });
    vi.stubGlobal("fetch", f);
    await expect(loadEtfYield("ZZZ")).rejects.toThrow();
    await new Promise((r) => setTimeout(r, 0));
    await expect(loadEtfYield("ZZZ")).rejects.toThrow();
    expect(f).toHaveBeenCalledTimes(2);
  });
});
