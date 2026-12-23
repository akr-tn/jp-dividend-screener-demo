import type { ReactNode } from "react";
import type { Extras as ExtrasData, Stock } from "../../types";
import { useStockDetail } from "../../hooks/useStockDetail";
import { fmt, md, oku, price, yen, ymd } from "../../lib/format";
import { causeBadges, regTag } from "../../lib/wording";
import TierBadge, { cappedFrom } from "../list/TierBadge";
import { finalScore } from "../../lib/finalScore";
import BarChart from "../../components/charts/BarChart";
import DividendCheckNote from "./DividendCheckNote";
import TrendCharts from "./TrendCharts";
import { dividendDates, daysUntil, shortWithWeekday, todayIso, weekdayChar } from "../../lib/exDividend";
import PriceChart from "../../components/charts/PriceChart";
import TechnicalCard from "./TechnicalCard";
import YieldChart from "../../components/charts/YieldChart";
import FinancialsTable from "./FinancialsTable";
import QuarterlyCard from "./QuarterlyCard";
import SignalCard from "./SignalCard";
import ChecklistCard from "./ChecklistCard";
import CutRiskCard from "./CutRiskCard";
import EarningsCard from "./EarningsCard";
import DataQualityCard from "./DataQualityCard";
import PolicyCard from "./PolicyCard";
import YieldViewsCard from "./YieldViewsCard";
import MoreCard from "./MoreCard";

function Kpi({ label, children }: { label: string; children: ReactNode }) {
  return <div className="kpi"><div className="l">{label}</div><div className="v">{children}</div></div>;
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <div className="card"><h3>{title}</h3>{children}</div>;
}

const REC: Record<string, string> = { strong_buy: "強い買い", buy: "買い", hold: "中立", underperform: "やや売り", sell: "売り" };

/** 採点には使わない参考情報。取れた項目だけを並べる。 */
function Extras({ s, x }: { s: Stock; x: ExtrasData }) {
  // 権利落ち日(Yahoo)から、買う期限(権利付き最終日)と権利確定日を求める(日本株は、約定の2営業日後に受け渡しのため)
  const kenri = dividendDates(x.ex_div_date);
  const today = todayIso();
  const countdown = (d: string) => { const n = daysUntil(d, today); return n > 0 ? `あと${n}日` : n === 0 ? "今日まで" : ""; };
  const untilEarnings = (d: string) => { const n = daysUntil(d, today); return n > 0 ? `あと${n}日` : n === 0 ? "今日" : ""; };
  const items: [string, ReactNode][] = [
    ["配当をもらう期限(権利付き最終日)", kenri ? <>{ymd(kenri.lastBuy)}<div className="sub">{weekdayChar(kenri.lastBuy)}曜の大引けまで{countdown(kenri.lastBuy) && `・${countdown(kenri.lastBuy)}`}</div></> : null],
    ["権利落ち日・権利確定日(計算)", kenri ? `${shortWithWeekday(kenri.exDate)}・${shortWithWeekday(kenri.record)}` : null],
    ["次回の決算発表(予定)", x.next_earnings ? <>{ymd(x.next_earnings)}<div className="sub">{weekdayChar(x.next_earnings)}曜{untilEarnings(x.next_earnings) && `・${untilEarnings(x.next_earnings)}`}(会社の発表で変わります)</div></> : null],
    ["予想PER", x.fwd_per == null ? null : `${fmt(x.fwd_per, 1)}(実績 ${fmt(s.metrics.per, 1)})`],
    ["予想EPS", x.fwd_eps == null ? null : price(x.fwd_eps)],
    ["予想の配当利回り(Yahoo)", x.fwd_yield == null ? null
      : `${fmt(x.fwd_yield, 2, "%")}(予想配当 ${fmt(x.fwd_dps, 1, "円")}${x.fwd_diff == null ? "" : `・実績より ${x.fwd_diff >= 0 ? "+" : ""}${fmt(x.fwd_diff, 0, "%")}`})${x.fwd_warn ? " ※実績と大きく違う" : ""}`],
    ["Yahooの5年平均利回り", x.yield_avg5_yahoo == null ? null : fmt(x.yield_avg5_yahoo, 2, "%")],
    [`営業CFの配当カバー(${x.cf_year ?? "-"}期)`, x.cash_div_cover == null ? null : fmt(x.cash_div_cover, 1, "倍")],
    ["配当の現金支払い", x.div_paid == null ? null : yen(x.div_paid)],
    ["自社株買い", x.buyback == null ? null : x.buyback > 0 ? yen(x.buyback) : "なし"],
    ["総還元性向(配当+自社株買い)", x.total_return == null ? null : fmt(x.total_return, 0, "%")],
    ["機関投資家の保有比率", x.inst_pct == null ? null : fmt(x.inst_pct, 0, "%")],
    [`アナリスト目標株価(${x.target_n ?? "-"}人)`, x.target_mean == null ? null
      : `${price(Math.round(x.target_mean))}(いまの株価より ${x.target_gap != null && x.target_gap >= 0 ? "+" : ""}${fmt(x.target_gap, 0, "%")}${x.rec_key && REC[x.rec_key] ? `・${REC[x.rec_key]}` : ""})`],
  ];
  if (items.every(([, v]) => v == null)) return null;
  return (
    <Card title="参考情報(総合スコアには使っていません)">
      <div className="grid">{items.map(([l, v]) => <Kpi key={l} label={l}>{v ?? "-"}</Kpi>)}</div>
      <p className="biz-note">Yahoo Financeの値です。予想・目標株価は、アナリストの予想で、当たる保証はありません。日付は変わることがあります。予想の配当利回りは、Yahooの「予想の年間配当」÷ 株価で、会社の公式の配当予想とは限りません。実績(直近12か月)と30%以上違うときは、特別配当や年度の変更、Yahooの誤りの可能性があります。配当をもらう期限は、Yahooの権利落ち日の前の営業日です(日本株は、約定の2営業日後に受け渡されるため、権利落ち日に買っても、その回の配当はもらえません)。権利確定日は、権利落ち日の翌営業日として計算した値で、会社の発表と違うことがあります。休日は、土日・祝日・12/31と1/1〜1/3で数えます。</p>
    </Card>
  );
}

/** 詳細の重い項目(グラフ・業績など)を読み込んでいる間の、場所取り。読み込めなかったときは、やり直しのボタンを出す */
/** 同業比の、比べている基準の中身。東証の業種平均か、取得銘柄どうしの中央値か */
function baseNote(src: string | null | undefined, v: number | null | undefined, n: number | null | undefined, digits: number) {
  if (v == null) return null;
  const label = src === "東証" ? `東証の業種平均 ${fmt(v, digits, "倍")}・${n}社` : `同業の中央値 ${fmt(v, digits, "倍")}・${n}銘柄`;
  return <span className="v-sub">({label})</span>;
}

function Pending({ error, retry, label }: { error: boolean; retry: () => void; label: string }) {
  return error
    ? <p className="hold-error" role="alert">{label}を読み込めません。<button type="button" className="retry" onClick={retry}>やり直す</button></p>
    : <div className="skeleton" role="status" aria-live="polite">{label}を読み込み中…</div>;
}

export default function StockDetail({ stock: s, onBack }: { stock: Stock; onBack: () => void }) {
  const m = s.metrics, g = s.signal;
  const { detail: d, error, retry } = useStockDetail(s);
  return (
    <section>
      <button className="back" onClick={onBack}>← 一覧へ</button>
      <div className="head">
        <h2>{s.name} <span className="sub">{s.code} {s.sector ?? ""}</span></h2>
        <div className="tags">
          {s.size && <span className="tag" title={s.size_basis === "時価総額" ? "JPXの規模区分がないため、時価総額からの目安" : "JPXの規模区分(TOPIX)"}>{s.size}株{s.size_basis === "時価総額" ? "*" : ""}</span>}
          {s.style && <span className={`tag style-${s.style}`}>{s.style}</span>}
          {causeBadges(m).map((b) => <span key={b.key} className={`c-badge c-${b.key}${b.weak ? " weak" : ""}`} title={b.title}>{b.text}</span>)}
        </div>
        <div>
          <span className="score" title="判定点(割安度・安定性・成長性から出した、0〜100の点)">{g.score}</span> <TierBadge s={s} />{cappedFrom(s) != null && <span className="sub" title="上限を掛ける前の点(素点)"> 元{cappedFrom(s)}</span>}
          {finalScore(s) != null && <div className="sub" title="総合点(参考) = 判定点 × 70% + チェックの達成率 × 30%。表示用で、判定には使いません。70:30は仮の初期値です">総合点(参考) {finalScore(s)}(判定点70%+チェック30%)</div>}
        </div>
      </div>

      {/* 3つのグラフは、詳細の先頭に(広い画面では、横に3つ。スマホでは、縦に並ぶ) */}
      <div className="two charts">
        <Card title={`配当利回りの推移(過去${m.yield_years ?? "-"}年・月末)`}>{d ? <YieldChart points={d.yield_history} avg={m.yield_avg} buyYield={m.buy_yield} /> : <Pending error={error} retry={retry} label="グラフ" />}</Card>
        <Card title={`1株当たり年間配当(${m.fy_month === 12 ? "暦年" : `${m.fy_month}月期`})`}>{d ? <><BarChart rows={d.annual_dividends} /><DividendCheckNote check={d.dividend_check} increase={m.increase_years} nocut={m.nocut_years} /></> : <Pending error={error} retry={retry} label="グラフ" />}</Card>
        <Card title="株価推移">{d ? <PriceChart points={d.price_history} ma={d.technical?.ma} /> : <Pending error={error} retry={retry} label="グラフ" />}</Card>
      </div>

      <div className="grid" style={{ margin: "12px 0" }}>
        <Kpi label={`株価(${md(m.price_date)}時点)`}>{price(m.price)}</Kpi>
        <Kpi label={regTag(m) ? `配当利回り(${m.reg_src === "count" || m.reg_src === "lower" ? "今期の予想で計算" : m.reg_src === "special" ? "特別配当を除く" : "特別配当を除く・推定"})` : "配当利回り"}>{fmt(m.yield, 2, "%")}</Kpi>
        <Kpi label="利回り偏差値">{m.yield_dev == null ? "-" : <>{fmt(m.yield_dev, 0)}<span className="v-sub">(50=過去平均)</span></>}</Kpi>
        <Kpi label="目安利回り">{fmt(m.buy_yield, 2, "%")}</Kpi>
        <Kpi label="目安株価">{m.buy_price == null ? "-" : price(m.buy_price)}</Kpi>
        <Kpi label="株価の変化(1年)">{m.price_chg_1y == null ? "-" : fmt(m.price_chg_1y, 1, "%")}</Kpi>
        <Kpi label="配当の変化(直近の決算期)">{m.div_chg_fy == null ? "-" : fmt(m.div_chg_fy, 1, "%")}</Kpi>
        <Kpi label="年間配当(直近12ヶ月)">{fmt(m.ttm_dividend, 1, "円")}</Kpi>
        <Kpi label="連続増配">{m.increase_years}年</Kpi>
        <Kpi label="非減配">{m.nocut_years}年</Kpi>
        <Kpi label="配当性向">{fmt(m.payout, 0, "%")}</Kpi>
        <Kpi label="PER">{fmt(m.per, 1)}</Kpi>
        <Kpi label="PBR">{fmt(m.pbr, 2)}</Kpi>
        <Kpi label="ROE">{fmt(m.roe, 1, "%")}</Kpi>
        <Kpi label="ROA">{fmt(m.roa, 1, "%")}</Kpi>
        <Kpi label="営業利益率">{fmt(m.op_margin, 1, "%")}</Kpi>
        <Kpi label="売上成長">{fmt(m.revenue_growth, 1, "%")}</Kpi>
        <Kpi label="利益成長">{fmt(m.earnings_growth, 1, "%")}</Kpi>
        <Kpi label="配当の成長率(年率)">{fmt(m.dividend_cagr, 1, "%")}</Kpi>
        <Kpi label="EPS(1株利益)の成長率(年率)">{m.eps_cagr == null ? "-" : <>{fmt(m.eps_cagr, 1, "%")}{m.eps_years ? <span className="v-sub">(直近{m.eps_years}期)</span> : null}</>}</Kpi>
        <Kpi label="有利子負債/自己資本">{fmt(m.debt_to_equity, 0, "%")}</Kpi>
        <Kpi label="借金の状態">{m.debt_status ?? "-"}{m.debt_status && <span className="v-sub">(有利子負債 {yen(m.debt_amt)}・現金等 {yen(m.cash_amt)})</span>}</Kpi>
        <Kpi label="自己資本比率">{fmt(m.equity_ratio, 0, "%")}</Kpi>
        <Kpi label="流動比率">{fmt(m.current_ratio, 2)}</Kpi>
        <Kpi label="FCFの配当カバー">{fmt(m.fcf_coverage, 1, "倍")}</Kpi>
        <Kpi label="株価の変動(年率)">{fmt(m.volatility, 0, "%")}</Kpi>
        <Kpi label="時価総額">{yen(m.market_cap)}</Kpi>
        <Kpi label="1日平均売買代金">{oku(m.avg_turnover)}</Kpi>
        <Kpi label="PER(自己履歴比)">{m.per_vs_self == null ? "-" : `${fmt(m.per_vs_self, 2, "倍")}(過去中央値 ${fmt(m.per_median, 1)})`}</Kpi>
        <Kpi label="PBR(自己履歴比)">{m.pbr_vs_self == null ? "-" : `${fmt(m.pbr_vs_self, 2, "倍")}(過去中央値 ${fmt(m.pbr_median, 2)})`}</Kpi>
        <Kpi label="株価位置(10年レンジ)">{m.price_pos == null ? "-" : `下から${m.price_pos}%`}</Kpi>
        <Kpi label="高値からの下落(3年)">{fmt(m.drawdown_3y, 1, "%")}</Kpi>
        <Kpi label="RSI(14日)">{fmt(m.rsi14, 0)}</Kpi>
        <Kpi label="52週の高値">{price(m.w52_high)}</Kpi>
        <Kpi label="52週の安値">{price(m.w52_low)}</Kpi>
        <Kpi label="52週レンジ内の位置">{m.w52_pos == null ? "-" : `下から${fmt(m.w52_pos, 0)}%`}</Kpi>
        <Kpi label="52週高値からの下落">{fmt(m.w52_from_high, 1, "%")}</Kpi>
        <Kpi label="ベータ(市場との連動)">{fmt(m.beta, 2)}</Kpi>
        <Kpi label="PER(同業比)">{fmt(m.per_vs_sector, 2, "倍")}{baseNote(m.per_sector_src, m.per_sector_base, m.per_sector_n, 1)}</Kpi>
        <Kpi label="PBR(同業比)">{fmt(m.pbr_vs_sector, 2, "倍")}{baseNote(m.pbr_sector_src, m.pbr_sector_base, m.pbr_sector_n, 2)}</Kpi>
      </div>
      {(m.per_vs_sector != null || m.pbr_vs_sector != null) && (
        <p className="sub yl-note">
          「同業比」は、同じ業種の基準に対する倍率です。{m.sector_base_month ? `基準は、東証が公表する、同じ市場・業種の平均(${m.sector_base_month}。上場している全社が対象)です。高配当株は、業種の平均より割安に出やすいので、点数は、0.8倍以下で割安とみなします。` : "基準は、今回取得した、同じ業種の高配当株の中央値です。業種全体の平均ではなく、高配当株どうしの比較なので、基準は、業種全体より低めです。"}1倍未満は、基準より割安という意味です。
        </p>
      )}

      <YieldViewsCard stock={s} est={d?.dividend_est} />

      <div className="two">
        <SignalCard signal={g} reasons={d?.reasons} metrics={m} />
        <Card title="配当方針"><PolicyCard s={s} /></Card>
      </div>
      {d && <EarningsCard e={d.earnings} />}
      <CutRiskCard stock={s} factors={d?.cut_risk_factors} />
      <DataQualityCard stock={s} items={d?.data_quality_items} />
      <ChecklistCard stock={s} />

      {!d && <Pending error={error} retry={retry} label="事業の概要・業績" />}
      {d?.extras && <Extras s={s} x={d.extras} />}

      {d?.business && (
        <Card title="事業の概要(英語)">
          <p className="biz-ind">
            {s.sector && <span>{s.sector}</span>}
            {d.industry_en && <span lang="en" translate="yes">{d.industry_en}</span>}
            {d.employees != null && <span>従業員 {d.employees.toLocaleString("ja-JP")}人</span>}
            {d.website && /^https?:\/\//.test(d.website) && <a href={d.website} target="_blank" rel="noopener noreferrer">公式サイト</a>}
          </p>
          <p className="biz" lang="en" translate="yes">{d.business}</p>
          <p className="biz-note">Yahoo Financeの英文の説明です(日本語の説明は取得できません)。日本語で読むには、ブラウザの翻訳機能が使えます。</p>
        </Card>
      )}

      {d && (
        <div className="two">
          <Card title="業績(年次)"><FinancialsTable rows={d.financials} /></Card>
          {d.quarters && <Card title="業績(四半期)"><QuarterlyCard quarters={d.quarters} yoy={m.quarter_yoy} /></Card>}
        </div>
      )}

      {/* 決算期ごとの推移のグラフは、詳細の一番下に置く(上の方は、利回り・配当・判定を優先) */}
      {d?.technical && <TechnicalCard t={d.technical} rsi={m.rsi14} points={d.price_history} unit="円" />}
      {d?.trends && <TrendCharts rows={d.trends} />}
      {d?.more && <MoreCard more={d.more} />}
    </section>
  );
}
