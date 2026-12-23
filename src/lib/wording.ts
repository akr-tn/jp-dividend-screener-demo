import type { Label, Metrics, Signal } from "../types";

/**
 * 画面に出す言葉。データ上の判定名(Label: 買い時 / 検討 / 様子見 / 見送り)は変えず、表示だけ言い換える。
 * 過去10年の検証で、買い時スコアは「その後の値上がり」を示すものではなかったため、「買い時」とは呼ばない。
 * 総合スコアは、割安度・安定性・成長性を合わせた点数なので、判定の名前は「候補」「注目」「様子見」「見送り」。
 * さらに、候補(買い時)のうち優良のものを「厳選」と呼ぶ(データ上の判定ではなく、画面で組み合わせる)。
 */
export const LABEL_TEXT: Record<Label, string> = { "買い時": "候補", "検討": "注目", "様子見": "様子見", "見送り": "見送り" };
export const labelText = (l: Label): string => LABEL_TEXT[l];

/**
 * 画面に出す6段階。厳選 = 候補(買い時)かつ優良。
 * 条件待ち = 素点(上限を掛ける前の点)は70以上なのに、割安の一致・規模・警告・指標不足などで、候補になれなかったもの(データ上は「検討」)。
 */
export type Tier = "厳選" | "候補" | "条件待ち" | "注目" | "様子見" | "見送り";
/** 候補になる点(pipeline/scoring.py の THRESHOLD_BUY と同じ。tests/test_criteria_notes.py が突き合わせる) */
export const TIER_BUY_MIN = 70;
export const tierOf = (s: { signal: { label: Label; raw_score?: number }; quality: boolean }): Tier => {
  if (s.signal.label === "買い時") return s.quality ? "厳選" : "候補";
  if (s.signal.label === "検討" && (s.signal.raw_score ?? 0) >= TIER_BUY_MIN) return "条件待ち";
  return LABEL_TEXT[s.signal.label] as Tier;
};

/** 「条件待ち」になった理由(候補になれなかった条件)。詳細画面の根拠と同じ判定を、短い言葉で */
export function waitingReasons(g: Signal): string[] {
  const out: string[] = [];
  for (const w of g.warnings) out.push(`警告: ${w}`);
  if (g.balance_gate && !g.balance_gate.passed) out.push(`${g.balance_gate.failed.join("・")}が基準(安定性${g.balance_gate.need.stability}点・成長性${g.balance_gate.need.growth}点)に届かない`);
  if (!g.gate.passed) out.push(g.gate.available.length === 0 ? "過去と比べられる指標がない"
    : `割安と言える指標が足りない(割安 ${g.gate.favorable.length}/${g.gate.available.length}、必要 ${g.gate.need})`);
  if (g.size_limit?.limited) out.push(`時価総額が${Math.round(g.size_limit.min / 1e8)}億円未満`);
  if (g.reliability && !g.reliability.passed) out.push("判定に使える指標が足りない");
  if (g.cut_risk_gate?.limited) out.push("減配リスクが「高」");
  if (g.drop_gate?.limited) out.push("株価の急落に、業績や配当の悪化が重なっている");
  return out;
}

/** 目安の水準(買い時利回り・買い時株価)の呼び方 */
export const GUIDE = { yield: "目安利回り", price: "目安株価", line: "目安ライン", score: "総合スコア", column: "総合" } as const;

type RegMetrics = Pick<Metrics, "reg_dividend" | "reg_src" | "reg_doc" | "ttm_dividend" | "yield_ttm">;
const yen = (v: number) => `${Number(v.toFixed(2))}円`;

/** 利回りを、直近12か月の配当ではなく「続く配当」で計算しているときの、短い印。していなければ null */
export const regTag = (m: RegMetrics): string | null =>
  m.reg_dividend == null ? null : m.reg_src === "special" ? "特除" : m.reg_src === "count" || m.reg_src === "lower" ? "予想" : "特除(推定)";

/** 「続く配当」で利回りを計算したときの説明。していなければ null */
export function specialNote(m: RegMetrics): string | null {
  if (m.reg_dividend == null) return null;
  const doc = m.reg_doc ? `決算短信(${m.reg_doc.t.replaceAll("-", "/")}発表)` : "決算短信";
  const why = {
    special: `${doc}によると、特別配当・記念配当が入っています(${(m.reg_doc?.extra ?? []).map(([y, v]) => `${y}年の決算期に${yen(v)}`).join("、")})。これを除いた普通配当`,
    count: `${doc}に特別配当の記載はなく、支払いの回数や時期が変わったため、1年分より多く入っています。今期の会社予想`,
    lower: `${doc}に特別配当の記載はなく、今期の会社予想が前期より低くなっています。その予想`,
    guess: "決算短信の内訳が、まだ取れていません。配当の並びから、特別配当・記念配当などの一度きりの分が混ざっているとみて、続くとみられる額",
  }[m.reg_src ?? "guess"];
  return `直近12か月の配当は${yen(m.ttm_dividend)}ですが、${why}の${yen(m.reg_dividend)}で利回りを計算しています${m.yield_ttm == null ? "" : `(そのまま計算すると${m.yield_ttm.toFixed(2)}%)`}`;
}

export interface CauseBadge { key: "increase" | "drop"; text: string; title: string; weak: boolean }

/**
 * 利回りが高く見える理由のバッジ。①増配で配当が増えた ②株価が大きく下がった(業績悪化・不祥事などの可能性)。
 * ②は、赤字・大幅減益・直近の減配が重なるときは、注意の印(⚠)を付ける。不祥事などの出来事そのものは、判定できない。
 */
export function causeBadges(m: Pick<Metrics, "yield_cause" | "price_chg_1y" | "div_chg_fy" | "drawdown_3y" | "drop_weak">): CauseBadge[] {
  const out: CauseBadge[] = [];
  const c = m.yield_cause;
  if (c === "increase" || c === "both") {
    out.push({ key: "increase", text: m.div_chg_fy == null ? "増配" : `増配+${Math.round(m.div_chg_fy)}%`, weak: false,
      title: `直近の決算期の配当が、前の期より${m.div_chg_fy == null ? "" : `${m.div_chg_fy.toFixed(1)}%`}増えました(10%以上で表示)` });
  }
  if (c === "drop" || c === "both") {
    const parts = [m.price_chg_1y != null ? `1年で${m.price_chg_1y.toFixed(1)}%` : null,
      m.drawdown_3y != null ? `3年の高値から${m.drawdown_3y.toFixed(1)}%` : null].filter(Boolean).join("、");
    const worst = Math.min(...[m.price_chg_1y, m.drawdown_3y].filter((v): v is number => v != null));
    out.push({ key: "drop", text: (Number.isFinite(worst) ? `急落${Math.round(worst)}%` : "急落") + (m.drop_weak ? "⚠" : ""), weak: !!m.drop_weak,
      title: `株価が大きく下がっています(${parts}。1年で-25%以下、または3年の高値から-30%以下で表示)。` + (m.drop_weak
        ? "赤字・大幅な減益・直近の減配のいずれかが重なっており、業績の悪化による下落の可能性があります。"
        : "業績や配当に大きな悪化は見えませんが、不祥事などの出来事は判定できません。原因を確認してください。") });
  }
  return out;
}

export const DISCLAIMER =
  "総合スコアは、割安度・安定性・成長性を、過去の数字から機械的に採点した目安です。過去の検証でも、割安度の指標が、その後の値上がりを示したわけではありません(安定性・成長性の決算の指標は、検証できていません)。投資助言ではありません。";
