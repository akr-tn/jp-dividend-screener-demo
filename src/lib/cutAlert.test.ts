import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { cutAlert } from "./cutAlert";

const mk = (m: Record<string, unknown>): Stock => ({ code: "1111", name: "A", metrics: { dividend_last: "2026-09-29", ttm_dividend: 50, fy_dividend: 50, ...m } }) as unknown as Stock;
const today = new Date("2026-12-23");

describe("減配・無配の印", () => {
  it("当てはまらなければ null。配当を一度も出していない銘柄は、無配にしない", () => {
    expect(cutAlert(mk({}), [], today)).toBeNull();
    expect(cutAlert(mk({ dividend_last: null, ttm_dividend: 0, fy_dividend: null }), [], today)).toBeNull();
  });
  it("無配予想・無配・減配予想・前期減配", () => {
    expect(cutAlert(mk({ est_src: "company", est_dividend: 0 }), [], today)?.label).toBe("無配予想");
    expect(cutAlert(mk({ ttm_dividend: 0 }), [], today)?.label).toBe("無配");
    expect(cutAlert(mk({ est_src: "company", est_dividend: 40 }), [], today)).toMatchObject({ label: "減配予想", level: "red" });
    expect(cutAlert(mk({ est_src: "estimate", est_dividend: 40 }), [], today)).toBeNull();          // 推定では、付けない
    expect(cutAlert(mk({ div_chg_fy: -20 }), [], today)).toMatchObject({ label: "前期減配", level: "past" });
  });
  it("減配の開示は、90日以内のものだけ", () => {
    const d = (t: string) => [{ id: "1", t, code: "1111", name: "A", title: "配当予想の修正(減配)", kind: "down" as const, url: null }];
    expect(cutAlert(mk({}), d("2026-12-01 15:00"), today)?.label).toBe("減配発表");
    expect(cutAlert(mk({}), d("2026-08-01 15:00"), today)).toBeNull();
  });
});
