import type { ReactNode } from "react";
import type { Etf, ReitDataset } from "../../types";
import { bigJpy, fmt, jpy, md, ymd } from "../../lib/format";
import { etfBuy, etfInZone, noDividends } from "../../lib/etf";
import BarChart from "../../components/charts/BarChart";
import PriceChart from "../../components/charts/PriceChart";
import YieldChart from "../../components/charts/YieldChart";
import TechnicalCard from "../detail/TechnicalCard";
import { useTech } from "../../lib/techData";
import ReitFinCard from "./ReitFinCard";
import { ltvHigh, payoutHigh } from "../../lib/reitFin";

function Kpi({ label, children }: { label: string; children: ReactNode }) {
  return <div className="kpi"><div className="l">{label}</div><div className="v">{children}</div></div>;
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <div className="card"><h3>{title}</h3>{children}</div>;
}

const signed = (v: number | null | undefined, d = 1): string => (v == null ? "-" : (v > 0 ? "+" : "") + v.toFixed(d) + "%");

interface Props {
  /** 読み込み中は null */
  reits: ReitDataset | null;
  error: string | null;
  code: string;
  onBack: () => void;
}

export default function ReitDetail({ reits, error, code, onBack }: Props) {
  const e = reits?.reits.find((x) => x.symbol === code);
  return (
    <section>
      <button className="back" onClick={onBack}>← 一覧へ</button>
      {error ? <p className="empty">{error}</p>
        : !reits ? <p className="empty">読み込み中…</p>
        : !e ? <p className="empty">{code} のデータが見つかりません(一覧から外れたか、取得に失敗しています)</p>
        : <Body e={e} data={reits} />}
    </section>
  );
}

function Body({ e, data }: { e: Etf; data: ReitDataset }) {
  const m = e.metrics;
  const group = data.groups.find((g) => g.name === e.group);
  const isEtf = e.group === "REIT指数ETF";
  const tech = useTech("reit", e.symbol)?.base ?? null;   // テクニカルは、別のファイル(一覧に入れない)
  return (
    <>
      {data.sample && !data.mock && <p className="etf-sample">⚠ このJ-REITのデータは合成サンプルです(実在の投資法人の実績ではありません)。</p>}
      <div className="head">
        <h2>{e.name} <span className="sub">{e.symbol}</span></h2>
        <div className="tags">
          <span className="tag">{e.group}</span>
          {e.category && <span className="tag" title="Yahoo Financeの分類(英語)">{e.category}</span>}
          {noDividends(e) && <span className="tag" title="分配金の履歴が取れていません。利回り・目安・分配の成長は出せません">分配金なし</span>}
          {etfBuy(e) === "buy" && <span className="q-badge" title="利回りが、過去10年の月末利回りの上位20%ライン(目安)以上で、直近の通年の分配も減っていません。利回りの位置だけの目安で、物件や借入の中身は見ていません">買い時</span>}
          {etfBuy(e) === "check" && <span className="c-badge c-check" title="利回りは目安以上ですが、直近の通年の分配が減っています。利回りが、株価の下落や、分配の不安定さで高く出ている可能性があります">要確認</span>}
          {etfInZone(e) && <span className="c-badge c-increase" title="現在の利回りが、過去10年の月末利回りの上位20%ライン(目安)以上です。割安とは限りません">利回り 目安以上</span>}
        </div>
      </div>
      {e.name_en && <p className="sub" lang="en">{e.name_en}</p>}

      {/* 3つのグラフは、詳細の先頭に(広い画面では、横に3つ。スマホでは、縦に並ぶ) */}
      <div className="two charts">
        <Card title={`利回りの推移(過去${m.yield_years ?? "-"}年・月末)`}><YieldChart points={e.yield_history ?? []} avg={m.yield_avg} buyYield={m.buy_yield} /></Card>
        <Card title="年間の分配金(暦年・円)"><BarChart rows={e.annual_dividends} digits={0} /></Card>
        <Card title="株価推移(円)"><PriceChart points={e.price_history} ma={tech?.ma} /></Card>
      </div>

      <div className="grid" style={{ margin: "12px 0" }}>
        <Kpi label={`株価(${md(m.price_date)}時点)`}>{jpy(m.price)}</Kpi>
        <Kpi label="利回り(直近12か月)">{fmt(m.yield, 2, "%")}</Kpi>
        <Kpi label="年間の分配金(直近12か月)">{jpy(m.ttm_dividend)}</Kpi>
        <Kpi label="目安利回り">{fmt(m.buy_yield, 2, "%")}</Kpi>
        <Kpi label="目安株価">{jpy(m.buy_price)}</Kpi>
        <Kpi label="目安まで">{m.to_buy_pct == null ? "-" : m.to_buy_pct <= 0 ? "目安以上" : `あと▲${m.to_buy_pct.toFixed(1)}%`}</Kpi>
        <Kpi label="利回り偏差値">{m.yield_dev == null ? "-" : `${fmt(m.yield_dev, 0)}(50=過去平均)`}</Kpi>
        <Kpi label={`平均利回り(${m.yield_years ?? "-"}年)`}>{fmt(m.yield_avg, 2, "%")}</Kpi>
        <Kpi label="分配の成長(年率・5年)">{signed(m.div_cagr_5y)}</Kpi>
        <Kpi label="分配の成長(年率・3年)">{signed(m.div_cagr_3y)}</Kpi>
        <Kpi label="直近の年の分配の変化">{signed(m.div_chg_last)}</Kpi>
        <Kpi label="連続増配">{noDividends(e) ? "-" : `${m.increase_years}年`}</Kpi>
        <Kpi label="非減配">{noDividends(e) ? "-" : `${m.nocut_years}年`}</Kpi>
        <Kpi label="年間の分配回数">{m.payments_12m}回</Kpi>
        <Kpi label={isEtf ? "純資産" : "時価総額"}>{bigJpy(m.market_cap)}</Kpi>
        <Kpi label="PBR(帳簿価額ベース)">{m.pbr == null ? "-" : `${m.pbr.toFixed(2)}倍`}</Kpi>
        <Kpi label="PER(参考)">{m.per == null ? "-" : `${m.per.toFixed(1)}倍`}</Kpi>
        {!isEtf && <Kpi label="LTV近似(有利子負債÷総資産)"><span className={ltvHigh(e) ? "warn-num" : undefined}>{fmt(m.ltv, 1, "%")}</span></Kpi>}
        {!isEtf && <Kpi label="自己資本比率">{fmt(m.equity_ratio, 1, "%")}</Kpi>}
        {!isEtf && <Kpi label="分配金÷FFO近似"><span className={payoutHigh(e) ? "warn-num" : undefined}>{fmt(m.payout_ffo, 0, "%")}</span></Kpi>}
        {!isEtf && <Kpi label="営業CF÷分配金">{m.ocf_cover == null ? "-" : `${m.ocf_cover.toFixed(2)}倍`}</Kpi>}
        <Kpi label="リターン(1年)">{signed(m.ret_1y)}</Kpi>
        <Kpi label="リターン(3年・年率)">{signed(m.ret_3y)}</Kpi>
        <Kpi label="リターン(5年・年率)">{signed(m.ret_5y)}</Kpi>
        <Kpi label="株価の変化(1年・分配金なし)">{signed(m.price_ret_1y)}</Kpi>
        <Kpi label="株価の変動(年率)">{fmt(m.volatility, 0, "%")}</Kpi>
        <Kpi label="高値からの下落(3年)">{fmt(m.drawdown_3y, 1, "%")}</Kpi>
        <Kpi label="最大下落(5年)">{fmt(m.max_drawdown_5y, 1, "%")}</Kpi>
        <Kpi label="株価位置(10年レンジ)">{m.price_pos == null ? "-" : `下から${m.price_pos}%`}</Kpi>
        <Kpi label="ベータ">{fmt(m.beta, 2)}</Kpi>
        <Kpi label="1日平均売買代金">{bigJpy(m.avg_turnover)}</Kpi>
        <Kpi label={`株価の履歴(${ymd(e.history_start)}〜)`}>{`${e.history_years}年`}</Kpi>
      </div>

      {!isEtf && <Card title="決算の数字(近似・Yahoo)"><ReitFinCard rows={e.fin} /></Card>}

      {group && <Card title={`グループ: ${group.name}`}><p style={{ margin: 0 }}>{group.note}</p></Card>}
      {tech && <TechnicalCard t={tech} points={e.price_history} unit="円" />}
      {e.description && (
        <div className="two">
          <Card title="投資法人の概要(英語)">
            <p className="biz" lang="en" translate="yes">{e.description}</p>
            <p className="biz-note">Yahoo Financeの英文の説明です(日本語の説明は取得できません)。日本語で読むには、ブラウザの翻訳機能が使えます。</p>
          </Card>
        </div>
      )}
      <p className="sub">
        J-REITは、決算の指標(PER・ROE・配当性向など)で評価しにくいので、総合スコアや優良の判定は付けていません。利回りは、直近12か月の分配金 ÷ 投資口価格(税引前)です。
        分配金は、賃料収入のほか、物件の売却益や、増資・借入の状況でも変わります。PBRは帳簿価額ベースで、REITの「NAV倍率」(不動産の時価ベース)とは別です。
        リターンは、分配金を再投資したとして計算した過去の実績で、将来を保証しません。
      </p>
    </>
  );
}
