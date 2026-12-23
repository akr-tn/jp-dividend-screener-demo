import type { Stock } from "../types";

/** 「テスト」タブのデータ(data/test_view.json。pipeline/testview.py)。いまの判定・目安株価とは別の、試しの判定 */
export type TestState = "buy" | "near" | "wait" | "ng";
export interface TestTarget {
  /** 目安株価に使った今期の1株配当。src: company=会社予想、special=一度きりの配当を除いた額(Yahooの予想)、low=実績・見込み・Yahooの予想のうち、いちばん低い額 */
  dv: number; src: "company" | "special" | "low";
  /** 目安利回り(%)。floor=true は、過去の利回りが低く、下限(3%)を使ったとき */
  y: number; floor: boolean;
  /** 目安株価(円)と、あと何%下がれば届くか(0以下なら、届いている) */
  px: number; drop: number;
  /** いまの株価での利回り(dv で計算) */
  now: number; months: number;
}
export interface TestJudge {
  st: TestState;
  /** 長く持てるかの条件ごとの結果(conditions と同じ順)。null は、確認できない */
  ok: (boolean | null)[]; v: string[];
  t: TestTarget | null;
  /** 目安株価を出せない理由 */
  no: string | null;
  /** PER・PBR ÷ 自分の過去の中央値。cheap = どちらかが1以下(どちらも取れなければ null) */
  per: number | null; pbr: number | null; cheap: boolean | null;
  /** 目安に届いても、買い時にしない理由(急落中・増配が遅い) */
  hold: string[];
  /** いまの状態になった、株価の日付 */
  since: string | null;
}
export interface TestData {
  conditions: string[];
  rules: { years: number; top_pct: number; min_yield: number; near_pct: number; crash_3y: number; crash_1y: number; min_grow: number };
  stocks: Record<string, TestJudge>;
}
export interface TestRow { s: Stock; j: TestJudge }

export const TEST_STATE_TEXT: Record<TestState, string> = { buy: "買い時", near: "あと少し", wait: "まだ安くない", ng: "長期保有の条件を満たさない" };

/** 状態の呼び方。長く持てるが、配当の額を確かめられないなどで目安株価がないものは、「まだ安くない」とは言わない */
export const stateText = (j: TestJudge): string => (j.st === "wait" && !j.t ? "目安を出せない" : TEST_STATE_TEXT[j.st]);

export const rowsOf = (stocks: readonly Stock[], data: TestData): TestRow[] =>
  stocks.flatMap((s) => (data.stocks[s.code] ? [{ s, j: data.stocks[s.code]! }] : []));

/** 状態ごとの並び。買い時・あと少しは、目安株価に対して安い順。まだ安くないは、目安を出せないものを最後に */
export const pick = (rows: readonly TestRow[], st: TestState): TestRow[] =>
  rows.filter((r) => r.j.st === st).sort((a, b) => (a.j.t?.drop ?? Infinity) - (b.j.t?.drop ?? Infinity) || a.s.code.localeCompare(b.s.code));

const half = (v: string) => v.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
/** コード・銘柄名で探す(全角・半角、空白の違いは無視する) */
export const searchRows = (rows: readonly TestRow[], q: string, max = 5): TestRow[] => {
  const k = half(q);
  return k ? rows.filter((r) => r.s.code.toLowerCase().startsWith(k) || half(r.s.name).includes(k)).slice(0, max) : [];
};

const ratio = (label: string, v: number | null) => (v == null ? null : `${label}は過去の中央値の${v.toFixed(2)}倍`);

/** 今安いか(または、まだ安くないか)の説明。1行ずつ */
export function priceNotes(j: TestJudge): string[] {
  if (!j.t) return [`目安株価を出せません: ${j.no ?? "データが足りない"}`];
  const out = [j.t.drop <= 0
    ? `目安株価より${Math.abs(j.t.drop).toFixed(1)}%安い`
    : `あと${j.t.drop.toFixed(1)}%下がると、目安株価に届く`];
  const r = [ratio("PER", j.per), ratio("PBR", j.pbr)].filter(Boolean).join("、");
  out.push(j.cheap == null ? "PER・PBRを過去と比べられず、割安かを確かめられない" : r + (j.cheap ? "" : "で、過去より割安とは言えない"));
  if (j.st !== "ng") out.push(...j.hold.map((h) => `${h}ので、買い時にしない`));
  return out;
}

/** 満たさなかった条件(値つき) */
export const failed = (j: TestJudge, conditions: readonly string[]): string[] =>
  conditions.flatMap((c, i) => (j.ok[i] ? [] : [`${c}: ${j.v[i]}`]));
