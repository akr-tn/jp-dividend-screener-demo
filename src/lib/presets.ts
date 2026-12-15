import type { Stock } from "../types";
import type { SortKey } from "./stocks";

/**
 * ワンクリックの絞り込み(プリセット)。ボタンを押すと、いまの絞り込みを置き換えて、この条件で絞り、並び順も合わせる。
 * 条件は、すべて満たす銘柄だけ(AND)。値が取れない(null)項目は、満たさない扱いで、その銘柄は除かれる。
 * 「厳しめ」の基準(連続増配10年以上・利回り4.5%以上など)にしている。条件の文は、ルールの名前をつなげて作る(表示と判定がずれないように)。
 */
export type PresetId = "increase" | "highLow" | "solid" | "growth" | "valueQuality";

type Rule = readonly [label: string, test: (s: Stock) => boolean];

const yieldOf = (s: Stock) => s.metrics.yield ?? 0;
const payoutBetween = (max: number) => (s: Stock) => { const p = s.metrics.payout; return p != null && p > 0 && p <= max; };   // 配当性向が取れて、0%超〜上限
const atLeast = (v: number | null | undefined, min: number) => v != null && v >= min;
const nocut = (years: number): Rule => [`非減配${years}年以上`, (s) => s.metrics.nocut_years >= years];
const yieldMin = (min: number): Rule => [`利回り${min}%以上`, (s) => yieldOf(s) >= min];

export interface Preset {
  id: PresetId;
  label: string;
  /** ボタンの横に出す、ひとことの説明 */
  hint: string;
  rules: readonly Rule[];
  /** 押したときの並び順(この列の、初期の向き) */
  sort: SortKey;
}

export const PRESETS: readonly Preset[] = [
  {
    id: "increase", label: "連続増配重視", sort: "inc",
    hint: "増配を長く続けていて、無理のない配当の銘柄",
    rules: [["連続増配10年以上", (s) => s.metrics.increase_years >= 10], nocut(10), yieldMin(3), ["配当性向60%以下", payoutBetween(60)]],
  },
  {
    id: "highLow", label: "高利回り×低配当性向", sort: "yield",
    hint: "利回りが高いのに、利益の半分以下しか配当に回していない銘柄(配当を、まだ増やせる余地)",
    rules: [yieldMin(4.5), ["配当性向50%以下", payoutBetween(50)], nocut(10)],
  },
  {
    id: "solid", label: "財務堅実", sort: "stability",
    hint: "借金が少なく、現金を稼げていて、赤字でない銘柄(不況でも、配当を守りやすい)",
    rules: [
      ["自己資本比率50%以上", (s) => atLeast(s.metrics.equity_ratio, 50)], ["流動比率1.5倍以上", (s) => atLeast(s.metrics.current_ratio, 1.5)],
      ["フリーキャッシュフロー黒字", (s) => s.metrics.fcf != null && s.metrics.fcf > 0], ["赤字でない", (s) => !s.metrics.latest_loss],
      nocut(10), yieldMin(3),
    ],
  },
  {
    id: "growth", label: "増配成長", sort: "growth",
    hint: "配当も、1株利益も、伸びている銘柄(これからも増配が続きやすい)",
    rules: [
      ["配当の年平均成長率10%以上", (s) => atLeast(s.metrics.dividend_cagr, 10)], ["EPSの年平均成長率8%以上", (s) => atLeast(s.metrics.eps_cagr, 8)],
      ["配当性向50%以下", payoutBetween(50)], nocut(10), yieldMin(3),
    ],
  },
  {
    id: "valueQuality", label: "割安×優良", sort: "valueScore",
    hint: "優良銘柄のうち、資産に対して株価が安く、利回りが過去より高い銘柄",
    rules: [["優良", (s) => s.quality], ["PBR1.2倍以下", (s) => s.metrics.pbr != null && s.metrics.pbr <= 1.2], ["利回り偏差値55以上", (s) => atLeast(s.metrics.yield_dev, 55)]],
  },
];

export const PRESET_IDS: readonly PresetId[] = PRESETS.map((p) => p.id);
export const isPresetId = (v: unknown): v is PresetId => PRESET_IDS.includes(v as PresetId);
export const presetOf = (id: PresetId): Preset => PRESETS.find((p) => p.id === id)!;

export const presetMatches = (id: PresetId, s: Stock): boolean => presetOf(id).rules.every(([, test]) => test(s));
/** ボタンに出す条件の文(「・」でつなぐ) */
export const presetConditions = (p: Preset): string => p.rules.map(([label]) => label).join("・");
/** プリセットごとの、該当する銘柄の数(いまの絞り込みは、関係なし) */
export const presetCounts = (stocks: readonly Stock[]): Record<PresetId, number> =>
  Object.fromEntries(PRESETS.map((p) => [p.id, stocks.filter((s) => presetMatches(p.id, s)).length])) as Record<PresetId, number>;
