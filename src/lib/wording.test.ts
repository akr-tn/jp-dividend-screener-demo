import { describe, expect, it } from "vitest";
import { DISCLAIMER, GUIDE, labelText } from "./wording";

describe("画面の言葉", () => {
  it("データ上の判定名は変えず、表示だけ「割安」にする", () => {
    expect(labelText("買い時")).toBe("割安");
    expect(labelText("検討")).toBe("検討");
    expect(labelText("様子見")).toBe("様子見");
  });
  it("目安の水準は「買い時」とは呼ばない", () => {
    for (const v of Object.values(GUIDE)) expect(v).not.toContain("買い時");
    expect(DISCLAIMER).toContain("値上がり");
  });
});
