import CutAlertBadge from "./CutAlertBadge";
import type { CutAlert } from "../../lib/cutAlert";
import { yieldFor, type DivBasis } from "../../lib/dividend";
import type { ReactNode } from "react";
import type { Stock } from "../../types";
import { finalScore } from "../../lib/finalScore";
import { daysToLastBuy, groupScore, inBuyZone, isHighDev, isLongTerm, isStalePrice, LONGTERM, reachPct, yieldInZone, type SortKey } from "../../lib/stocks";
import { passCount } from "../../lib/watch";
import { dividendDates } from "../../lib/exDividend";
import { fmt, md, price, yen, yenShort } from "../../lib/format";
import { causeBadges, specialNote } from "../../lib/wording";
import { mixCoef, mixLevel } from "../../lib/mix";
import { POLICY_SHORT, policyNote } from "../../lib/policy";
import TierBadge, { cappedFrom } from "./TierBadge";

/** 自分の保有銘柄(ポートフォリオのタブで読み込んだもの)の印 */
export const HeldBadge = () => <span className="h-badge" title="保有中(ポートフォリオのタブで読み込んだ保有銘柄)">保有</span>;

export interface Ctx {
  priceDate: string | null;
  favs: ReadonlySet<string>;
  /** 保有している日本株のコード(名前の横に、「保有」の印を出す) */
  held: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  /** ウォッチ銘柄の減配・無配の印(コード → 印) */
  alerts?: ReadonlyMap<string, CutAlert>;
  /** 配当の基準(実績=直近12か月、予想=会社予想)。利回りの列の表示を切り替える */
  divBasis: DivBasis;
}

interface Column {
  /** 見出し。「|」は、列が狭くて折り返すときの、折り返してよい位置(広いときは、1行のまま) */
  label: string;
  numeric?: boolean;
  /** 見出しの下に出す補足 */
  sub?: (ctx: Ctx) => ReactNode;
  /** セルのクラス(強調など) */
  cls?: (s: Stock, ctx: Ctx) => string;
  title?: string;
  render: (s: Stock, ctx: Ctx) => ReactNode;
}

/** 3つの点数(割安度・安定性・成長性)の列。70以上は緑、50未満は赤。取れなければ「-」 */
function scoreColumn(label: string, key: "value" | "stability" | "growth", title: string): Column {
  return {
    label, numeric: true, title,
    cls: (s) => { const v = groupScore(s, key); return v == null ? "" : v >= 70 ? "sc-hi" : v < 50 ? "sc-lo" : ""; },
    render: (s) => { const v = groupScore(s, key); return v == null ? "-" : v; },
  };
}

const COLUMNS: Record<SortKey, Column> = {
  /** お気に入り(一番左に、単独の列)。セルのどこを押しても切り替わる(StockTable 側で処理)。ボタンは、キーボード操作と読み上げ用 */
  fav: {
    label: "★",
    title: "お気に入り(見出しを押すと、お気に入りを上に並べ替え)",
    cls: () => "fav-cell",
    render: (s, { favs, onToggleFav }) => {
      const fav = favs.has(s.code);
      return <button type="button" className={"star-btn" + (fav ? " on" : "")} aria-pressed={fav}
        aria-label={fav ? `${s.name}をお気に入りから外す` : `${s.name}をお気に入りに追加`}
        onClick={(e) => { e.stopPropagation(); onToggleFav(s.code); }}>{fav ? "★" : "☆"}</button>;
    },
  },
  stock: {
    label: "銘柄",
    cls: () => "stock-cell",
    render: (s, { held }) => {
      return (
        <div className="who">
          <div className="who-text">
            <div className="name-line">
              <b className="name-text" title={s.name}>{s.name}</b>
              <span className="badges">
                {held.has(s.code) && <HeldBadge />}
                {s.quality && <span className="q-badge" title="優良銘柄(非減配・連続増配が基準以上で、警告なし)">優良</span>}
                {s.cut_risk?.level === "高" && <span className="c-badge c-drop" title="減配リスクが「高」(配当性向・赤字・営業CF・会社予想などの目安。詳しくは詳細の「減配リスク」)">減配注意</span>}
                {s.data_quality?.level === "不足" && <span className="c-badge dq-short" title="データ不足: 取れていない項目が多い、または配当の履歴・決算データが少ない・古いため、判定の根拠が少なめです(詳しくは詳細の「データの質」)">データ不足</span>}
                {isLongTerm(s) && <span className="lt-badge" title={`長期保有向き(非減配${LONGTERM.minNocut}年以上・連続増配${LONGTERM.minIncrease}年以上・時価総額${LONGTERM.minCapOku}億円以上。利回りは問わない)`}>長期</span>}
                {causeBadges(s.metrics).map((b) => <span key={b.key} className={`c-badge c-${b.key}${b.weak ? " weak" : ""}`} title={b.title}>{b.text}</span>)}
              </span>
            </div>
            {s.sector && <div className="sub sector-part">{s.sector}</div>}
          </div>
        </div>
      );
    },
  },
  code: { label: "コード", cls: () => "code-cell", render: (s) => s.code },
  name: { label: "銘柄", render: (s, { held, alerts }) => <>{s.name}<CutAlertBadge a={alerts?.get(s.code)} />{held.has(s.code) && <HeldBadge />}{s.quality && <span className="q-badge" title="優良銘柄(非減配・連続増配が基準以上で、警告なし)">優良</span>}{causeBadges(s.metrics).map((b) => <span key={b.key} className={`c-badge c-${b.key}${b.weak ? " weak" : ""}`} title={b.title}>{b.text}</span>)}</> },
  sector: { label: "業種", cls: () => "sector-cell", render: (s) => s.sector ?? "-" },
  size: {
    label: "規模",
    title: "規模区分(JPXのTOPIX規模区分。ないものは、時価総額からの目安で、「*」付き)。くわしくでは、下段に時価総額(兆・億円)。並べ替えは、時価総額の大きい順(押すたびに、大きい順・小さい順)",
    render: (s) => (
      <>
        {s.size ?? "-"}
        {s.size && s.size_basis === "時価総額" && <span className="sub" title="JPXの規模区分がないため、時価総額からの目安です"> *</span>}
        {s.metrics.market_cap != null && <div className="sub size-cap" title={`時価総額 ${yen(s.metrics.market_cap)}`}>{yenShort(s.metrics.market_cap)}</div>}
      </>
    ),
  },
  style: { label: "景気区分", render: (s) => (s.style ? <span className={`style style-${s.style}`}>{s.style}</span> : "-") },
  price: {
    label: "株価", numeric: true,
    sub: ({ priceDate }) => priceDate && <div className="th-sub">{md(priceDate)}時点</div>,
    render: (s, { priceDate }) => (
      <>
        {price(s.metrics.price)}
        {s.metrics.buy_price != null && <div className="sub" title="この株価まで下がると、利回りが目安利回りになります">目安 {price(s.metrics.buy_price)}</div>}
        {isStalePrice(s, priceDate) && <div className="sub stale" title="他の銘柄より古い株価です(取引停止・取得の遅れなど)">{md(s.metrics.price_date)}時点</div>}
      </>
    ),
  },
  yield: {
    label: "利回り", numeric: true, cls: (s, ctx) => (yieldInZone(s, ctx.divBasis) ? "in-zone" : ""),   // 緑=いまの基準(実績/予想)の利回りが、目安利回り以上
    render: (s, ctx) => ctx.divBasis === "forecast" ? (
      <>
        <b title="会社の予想の年間配当 ÷ 株価">{fmt(yieldFor(s, "forecast"), 2, "%")}</b>
        {s.metrics.buy_yield != null && <div className="sub" title={(s.metrics.fwd_warn ? "予想が実績と大きく違います(株式分割などで、基準がずれている疑い)ので、緑にしません。" : "") + `過去10年の月末利回りの上位20%ライン。予想の利回りがこれ以上なら、緑で表示します(直近12か月の実績の利回りは ${fmt(s.metrics.yield, 2, "%")})`}>目安 {fmt(s.metrics.buy_yield, 2, "%")}{s.metrics.fwd_warn ? " ⚠" : ""}</div>}
      </>
    ) : (
      <>
        <b title={specialNote(s.metrics) ?? undefined}>{fmt(s.metrics.yield, 2, "%")}{s.metrics.reg_dividend != null && <span className="sub" aria-label="特別配当などを除いた利回り"> 特除</span>}</b>
        {s.metrics.buy_yield != null && <div className="sub" title="過去10年の月末利回りの上位20%ライン。いまの利回りがこれ以上なら、緑で表示します">目安 {fmt(s.metrics.buy_yield, 2, "%")}</div>}
      </>
    ),
  },
  avg: { label: "平均|利回り", numeric: true, render: (s) => fmt(s.metrics.yield_avg, 2, "%") },
  yieldDev: {
    label: "利回り|偏差値", numeric: true, cls: (s) => (isHighDev(s) ? "in-zone" : ""),
    title: "過去の月末利回りの平均を50とした偏差値(60以上は平均より1標準偏差以上高い)",
    render: (s) => fmt(s.metrics.yield_dev, 0),
  },
  /** 到達率: 現在の利回りが、目安利回り(過去10年の上位20%ライン)の何%か。100%以上=買い時圏(緑)、90%以上は黄 */
  reach: {
    label: "到達率", numeric: true,
    title: "現在の利回り ÷ 目安利回り(過去10年の月末利回りの上位20%ライン)。100%以上なら、目安の利回りに届いています(緑)。90%以上は、もう少し(黄)",
    cls: (s) => { const r = reachPct(s); return r == null ? "" : r >= 100 ? "reach-hi" : r >= 90 ? "reach-mid" : ""; },
    render: (s) => { const r = reachPct(s); return r == null ? "-" : `${Math.round(r)}%`; },
  },
  market: { label: "市場", render: (s) => s.market ?? "-" },
  /** 配当をもらう期限(権利付き最終日)。権利落ち日(Yahoo)の前営業日で、この日の大引けまでに持っていれば、その回の配当をもらえる */
  policy: {
    label: "配当|方針",
    title: "会社が掲げている配当方針の種類(ウォッチ銘柄を、IR資料で調べた結果)。累進=累進配当 / 安定=安定配当 / 性向=配当性向の目標 / DOE=DOEの目標 / 連動=業績連動 / 他=その他。調べていない銘柄は「-」。マウスを乗せると、種類・目標・文章が出ます",
    cls: (s) => (s.policy_type === "累進配当" ? "sc-hi" : ""),
    render: (s) => s.policy_type && s.policy_type !== "未確認"
      ? <span title={`${s.policy_type}${s.policy_target ? `(${s.policy_target})` : ""}\n${s.policy}\n${policyNote(s.policy_type)}`} style={{ cursor: "help" }}>{POLICY_SHORT[s.policy_type]}</span>
      : "-",
  },
  lastBuy: {
    label: "権利付き|最終日", numeric: true,
    title: "配当をもらう期限。この日の大引けまでに株を持っていれば、その回の配当をもらえます(権利落ち日の前営業日。権利落ち日はYahoo Financeの予定で、会社の発表で変わります)。下の行は、あと何日か",
    render: (s) => {
      const k = dividendDates(s.ex_div_date), n = daysToLastBuy(s);
      return k == null || n == null ? "-" : <>{md(k.lastBuy)}<div className="sub">{n === 0 ? "今日" : `あと${n}日`}</div></>;
    },
  },
  buyYield: { label: "目安|利回り", numeric: true, render: (s) => fmt(s.metrics.buy_yield, 2, "%") },
  toBuy: {
    label: "目安|株価", numeric: true,
    render: (s) => {
      const m = s.metrics;
      return (
        <>
          {m.buy_price == null ? "-" : price(m.buy_price)}
          {m.to_buy_pct != null && !inBuyZone(s) && <div className="sub">あと▲{m.to_buy_pct.toFixed(1)}%</div>}
        </>
      );
    },
  },
  inc: { label: "連続|増配", numeric: true, render: (s) => `${s.metrics.increase_years}年` },
  nocut: { label: "非減配", numeric: true, render: (s) => `${s.metrics.nocut_years}年` },
  cagr: { label: "増配率|(年率)", numeric: true, title: "配当の年平均成長率", render: (s) => fmt(s.metrics.dividend_cagr, 1, "%") },
  payout: { label: "配当|性向", numeric: true, render: (s) => fmt(s.metrics.payout, 0, "%") },
  roe: { label: "ROE", numeric: true, render: (s) => fmt(s.metrics.roe, 1, "%") },
  per: { label: "PER", numeric: true, render: (s) => fmt(s.metrics.per, 1) },
  pbr: { label: "PBR", numeric: true, render: (s) => fmt(s.metrics.pbr, 2) },
  mix: {
    label: "MIX", numeric: true,
    title: "MIX係数(PER × PBR)。10以下=濃い緑、15以下=青、20以下=紫。判定には使わない。赤字・債務超過は「-」",
    cls: (s) => { const lv = mixLevel(mixCoef(s)); return lv ? `mix-${lv}` : ""; },
    render: (s) => fmt(mixCoef(s), 1),
  },
  cap: { label: "時価|総額", numeric: true, title: "株価 × 発行済み株式数(Yahoo Finance)", render: (s) => yen(s.metrics.market_cap) },
  valueScore: scoreColumn("割安度", "value", "割安度(0〜100)。利回りの水準・過去との比較・PER・PBR・株価位置・タイミング"),
  stability: scoreColumn("安定性", "stability", "安定性(0〜100)。非減配・配当性向・黒字・有利子負債・自己資本比率・フリーCF・株価の変動"),
  growth: scoreColumn("成長性", "growth", "成長性(0〜100)。配当・売上・利益・EPSの成長、連続増配、ROE・営業利益率"),
  pass: {
    label: "定番条件|チェック", numeric: true,
    title: "チェックリスト(10項目)で、○(満たす)の数。判定できない項目は、数えません。総合スコアや優良とは別の基準です(詳細画面で、項目ごとに見られます)",
    render: (s) => s.checklist ? <><b>{passCount(s)}</b><span className="sub"> / 10</span></> : "-",
  },
  /** 総合点(参考) = 判定点×70% + チェックの達成率×30%。表示用(判定には使わない) */
  cutrisk: {
    label: "減配|リスク", numeric: false,
    title: "減配リスク(低・中・高)。配当性向・赤字・営業CFの配当カバー・会社予想の配当・直近の四半期・自己資本比率などを、決まったルールで足し引きした目安です(買い時の点数とは別)。見出しを押すと、リスクの低い順に並べ替え(判定不可は末尾)。理由は、詳細の「減配リスク」",
    render: (s) => {
      const r = s.cut_risk;
      if (!r?.level) return <span className="sub" title="判定に使える観点が少なく、判定不可です">-</span>;
      return <span className={`c-badge ${r.level === "低" ? "c-increase" : r.level === "中" ? "c-check" : "c-drop"}`} title={`危険の点 ${r.pts}(1以下=低・2〜3=中・4以上=高)`}>{r.level}</span>;
    },
  },
  final: {
    label: "総合点|(参考)", numeric: true,
    title: "総合点(参考) = 判定点 × 70% + チェックの達成率 × 30%(0〜100)。表示用で、判定(候補・注目など)には使いません。70:30は、仮の初期値です(毎日の記録で、あとから見直します)。チェックが判定できない銘柄は「-」",
    cls: (s) => { const v = finalScore(s); return v == null ? "" : v >= 70 ? "sc-hi" : v < 50 ? "sc-lo" : ""; },
    render: (s) => { const v = finalScore(s); return v == null ? "-" : <b>{v}</b>; },
  },
  buy: {
    label: "買時|判定", numeric: true,
    title: "買時判定(候補・注目など)と、判定点(割安度・安定性・成長性から出した、0〜100の点。チェックは入っていません)。下の行は、目安利回りになる株価まであと何%下がればよいか(過去の統計で、値上がりを示すものではありません)",
    render: (s) => (
      <>
        {s.signal.warnings.length > 0 && <span className="warn-mark" title={s.signal.warnings.join("\n")}>⚠</span>}
        <TierBadge s={s} /> <b>{s.signal.score}</b>
        {(cappedFrom(s) != null || (s.metrics.to_buy_pct != null && !inBuyZone(s))) && (
          <div className="sub">
            {cappedFrom(s) != null && <span title="上限を掛ける前の点(素点)。警告・割安の一致・規模・指標不足などで、点の上限が69点になっています">元{cappedFrom(s)} </span>}
            {s.metrics.to_buy_pct != null && !inBuyZone(s) && (
              <span title={s.metrics.buy_price == null ? undefined : `目安株価 ${price(s.metrics.buy_price)}`}>あと▲{s.metrics.to_buy_pct.toFixed(1)}%</span>
            )}
          </div>
        )}
      </>
    ),
  },
  score: {
    label: "判定|点", numeric: true,
    render: (s) => (
      <>
        {s.signal.warnings.length > 0 && <span className="warn-mark" title={s.signal.warnings.join("\n")}>⚠</span>}
        {s.signal.score} <TierBadge s={s} />
      </>
    ),
  },
};

export type Layout = "simple" | "full";

/** かんたん表示で、広い画面(1200px以上)のときだけ出す列。狭い画面では隠す(横にスクロールさせないため) */
export const WIDE_ONLY: ReadonlySet<SortKey> = new Set<SortKey>(["size", "style", "inc", "nocut"]);

/** かんたん表示で、幅600px以上のときだけ出す列(チェック・総合点(参考))。スマホ(縦)では、銘柄名が読めなくなり、横にスクロールするため、隠す */
/** くわしく表示で、画面が広いとき(1900px以上)だけ出す列。1900px未満は、銘柄の列が狭くなりすぎるので、隠す */
export const XWIDE_ONLY: ReadonlySet<SortKey> = new Set<SortKey>(["policy", "cutrisk"]);

export const MID_ONLY: ReadonlySet<SortKey> = new Set<SortKey>(["pass", "final"]);

/**
 * 表示ごとの列の並び(絞り込みの有無に関わらず同じ)。お気に入り(★)は、一番左に、単独の列。株価・利回りの列には、買い時の株価・利回りも、下の行に出す
 * (現在値と買い時の水準を、同じ場所で見比べるため)。買い時の列は、判定とスコア、下に「あと▲○%」。
 * simple: 銘柄・株価・利回り・判定・チェック・総合点(参考)(判定 → チェック → 総合点(参考)の並びは、くわしくと同じ)。スマホ(縦)でも横にスクロールせず、判定が一目で分かる。
 *         幅600px以上で、チェック・総合点(参考)も出す(MID_ONLY)
 *         広い画面(1200px以上)では、規模・景気区分・連続増配・非減配・チェックの列も出す(WIDE_ONLY)
 * full: すべての列(横に長いので、コードと銘柄は左に固定する)
 *       点数の並びは、割安度・安定性・成長性 → 判定(その3つから出す) → チェック → 総合点(参考)(判定点とチェックを合わせる)。計算の流れの順に、左から右へ
 */
export const VIEW_COLUMNS: Record<Layout, SortKey[]> = {
  simple: ["fav", "code", "stock", "size", "style", "price", "yield", "inc", "nocut", "buy", "pass", "final"],
  full: ["fav", "code", "stock", "sector", "market", "size", "style", "price", "yield", "reach", "avg", "yieldDev", "inc", "nocut", "cutrisk", "policy", "payout", "per", "pbr", "mix", "valueScore", "stability", "growth", "buy", "pass", "final", "lastBuy"],     // 配当性向・PER・PBRは、くわしくだけ(かんたんは、詳細画面で見る
};

/** 切り替えたときの初期の並び順(どちらのタブも、買い時スコア) */

export const columnFor = (key: SortKey): Column => COLUMNS[key];
