import { describe, expect, it } from "vitest";
import type { Stock } from "../types";
import { defaultDir, defaultFilters, filterStocks, sortStocks, type SortKey } from "./stocks";
import { isPolicyType, policyCounts, policyNote, policyRank, POLICY_SHORT, POLICY_TYPES } from "./policy";
import { normalizePrefs, type ListPrefs } from "./prefs";
import { defaultWatchSort } from "./watch";

const st = (code: string, t?: Stock["policy_type"]) => ({ code, name: code, policy_type: t, metrics: { nocut_years: 0 }, signal: { label: "検討", score: 50 }, updated: "x" }) as unknown as Stock;
const none = new Set<string>();

describe("配当方針の種類", () => {
  it("7種類で、説明がある。決まった名前だけが、種類として通る", () => {
    expect(POLICY_TYPES.map((p) => p.type)).toEqual(["累進配当", "安定配当", "配当性向目標", "DOE目標", "業績連動", "その他", "未確認"]);
    expect(isPolicyType("累進配当")).toBe(true);
    expect(isPolicyType("累進")).toBe(false);
    expect(isPolicyType(5)).toBe(false);
    expect(policyNote("未確認")).toContain("確認できていない");
  });
  it("種類ごとの銘柄数を数える。種類がない銘柄は数えない", () => {
    const m = policyCounts([st("1", "累進配当"), st("2", "累進配当"), st("3", "安定配当"), st("4")]);
    expect(m.get("累進配当")).toBe(2);
    expect(m.get("安定配当")).toBe(1);
    expect(m.has("未確認")).toBe(false);
  });
  it("絞り込み: 種類を選ぶと、その種類だけ。空なら絞らない。調べていない銘柄は、種類を選ぶと出ない", () => {
    const a = st("1", "累進配当"), b = st("2", "安定配当"), c = st("3");
    expect(filterStocks([a, b, c], { ...defaultFilters, policyType: "累進配当" }, none)).toEqual([a]);
    expect(filterStocks([a, b, c], { ...defaultFilters, policyType: "その他" }, none)).toEqual([]);
    expect(filterStocks([a, b, c], defaultFilters, none)).toHaveLength(3);
  });
  it("保存した設定の読み込み: 決まった名前だけ通り、それ以外は空に戻す", () => {
    const fb: ListPrefs = { view: "all", layout: "simple", board: false, boardUnit: "d", boardTheme: "light", filters: defaultFilters, sortKey: "score", sortDir: -1, watchSort: defaultWatchSort, divBasis: "actual" };
    const isKey = (k: string): k is SortKey => k === "score";
    expect(normalizePrefs({ filters: { policyType: "DOE目標" } }, fb, isKey).filters.policyType).toBe("DOE目標");
    expect(normalizePrefs({ filters: { policyType: "あやしい" } }, fb, isKey).filters.policyType).toBe("");
  });
});

describe("一覧の「配当方針」の列", () => {
  it("短い名前は、すべての種類にある。2〜3文字(未確認は「-」)", () => {
    for (const p of POLICY_TYPES) expect(POLICY_SHORT[p.type], p.type).toBeTruthy();
    expect(POLICY_SHORT["未確認"]).toBe("-");
    expect(POLICY_TYPES.filter((p) => p.type !== "未確認").every((p) => POLICY_SHORT[p.type].length <= 3)).toBe(true);
  });
  it("並べ替え: 累進配当が先頭、種類のない銘柄は、向きに関わらず末尾", () => {
    expect(policyRank("累進配当")).toBe(0);
    expect(policyRank(undefined)).toBeNull();
    const a = st("1", "安定配当"), b = st("2", "累進配当"), c = st("3"), d = st("4", "配当性向目標");
    expect(defaultDir("policy")).toBe(1);
    expect(sortStocks([a, b, c, d], "policy", 1, none).map((x) => x.code)).toEqual(["2", "1", "4", "3"]);
    expect(sortStocks([a, b, c, d], "policy", -1, none).map((x) => x.code)).toEqual(["4", "1", "2", "3"]);
  });
});
