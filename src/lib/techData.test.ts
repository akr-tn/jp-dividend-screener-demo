import { afterEach, describe, expect, it, vi } from "vitest";
import { loadTech } from "./techData";

afterEach(() => vi.unstubAllGlobals());

describe("loadTech", () => {
  it("銘柄ごとのファイルを読み、同じ銘柄は1回だけ読む", async () => {
    const f = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ base: null, jpy: null }) });
    vi.stubGlobal("fetch", f);
    await loadTech("etf", "VYM");
    await loadTech("etf", "VYM");
    expect(f).toHaveBeenCalledTimes(1);
    expect(f.mock.calls[0][0]).toBe("data/etf-tech/VYM.json");
  });
  it("読めなかったときは、覚えない(次に、やり直せる)", async () => {
    const f = vi.fn().mockResolvedValue({ ok: false, status: 404 });
    vi.stubGlobal("fetch", f);
    await expect(loadTech("reit", "8951")).rejects.toThrow();
    await new Promise((r) => setTimeout(r, 0));
    await expect(loadTech("reit", "8951")).rejects.toThrow();
    expect(f).toHaveBeenCalledTimes(2);
    expect(f.mock.calls[0][0]).toBe("data/reit-tech/8951.json");
  });
});
