import type { ReactNode } from "react";
import type { Etf, EtfDataset } from "../../types";
import { fmt, md, ymd } from "../../lib/format";
import { etfBuy, etfInZone, etfYield, fxLevel, makeMoney, noDividends, type Ccy } from "../../lib/etf";
import BarChart from "../../components/charts/BarChart";
import PriceChart from "../../components/charts/PriceChart";
import YieldChart from "../../components/charts/YieldChart";
import TechnicalCard from "../detail/TechnicalCard";
import { useTech } from "../../lib/techData";
import { useEtfYield } from "../../lib/yieldData";
import { freqLabel } from "../../lib/yieldLines";

function Kpi({ label, children }: { label: string; children: ReactNode }) {
  return <div className="kpi"><div className="l">{label}</div><div className="v">{children}</div></div>;
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <div className="card"><h3>{title}</h3>{children}</div>;
}

const signed = (v: number | null | undefined, d = 1): string => (v == null ? "-" : (v > 0 ? "+" : "") + v.toFixed(d) + "%");

interface Props {
  /** 読み込み中は null */
  etfs: EtfDataset | null;
  error: string | null;
  symbol: string;
  /** 金額の通貨(ドル/円)は、一覧と同じ設定を使う */
  ccy: Ccy;
  onCcy: (c: Ccy) => void;
  onBack: () => void;
}

export default function EtfDetail({ etfs, error, symbol, ccy, onCcy, onBack }: Props) {
  const e = etfs?.etfs.find((x) => x.symbol === symbol);
  return (
    <section>
      <button className="back" onClick={onBack}>← 一覧へ</button>
      {error ? <p className="empty">{error}</p>
        : !etfs ? <p className="empty">読み込み中…</p>
        : !e ? <p className="empty">{symbol} のデータが見つかりません(一覧から外れたか、取得に失敗しています)</p>
        : <Body e={e} data={etfs} ccy={ccy} onCcy={onCcy} />}
    </section>
  );
}

function Body({ e, data, ccy, onCcy }: { e: Etf; data: EtfDataset; ccy: Ccy; onCcy: (c: Ccy) => void }) {
  const m = e.metrics;
  const money = makeMoney(data, ccy);
  const yen = money.ccy === "jpy" && e.jpy ? e.jpy : null;       // 円建ての実績(取れていなければ、ドル建てのまま)
  // 利回りの推移・平均・偏差値・目安は、円のときは、円建ての履歴から出したもの(為替の動きで、ドル建てとは違う)。古いデータにはないので、そのときは、ドル建てのまま
  // 利回りの推移は、新しいデータでは、銘柄ごとのファイル(営業日ごと。約2,500点)を、詳細を開いたときに読む。古いデータは、一覧の中に入っている
  const inlineYield = (e.yield_history?.length ?? 0) > 0 || (e.jpy?.yield_history?.length ?? 0) > 0;
  const yf = useEtfYield(e.symbol, !inlineYield);
  const baseHist = inlineYield ? (e.yield_history ?? []) : (yf.data?.base ?? []);
  const jpyHist = inlineYield ? (e.jpy?.yield_history ?? []) : (yf.data?.jpy ?? []);
  const yLoading = !inlineYield && yf.status === "loading";
  const yy = yen && jpyHist.length > 0 ? { ...yen, yield_history: jpyHist } : null;
  const yShow = yy ?? { ...m, yield_history: baseHist };
  const techFile = useTech("etf", e.symbol);                     // テクニカルは、別のファイル(一覧に入れない)。表示の通貨に合わせる(円建ては、円に換算した日足から)
  const tech = (yen ? techFile?.jpy : techFile?.base) ?? null;
  const ret = (k: "ret_1y" | "ret_3y" | "ret_5y") => (yen ? yen[k] : m[k]);
  const unit = yen ? "円" : "ドル";
  const group = data.groups.find((g) => g.name === e.group);
  const sectorMax = Math.max(1, ...e.sectors.map((s) => s.pct));
  const stock = e.kind === "stock";                                // 米国の個別株(ETFではない)。会社の指標を出し、ETF専用の項目は隠す
  const co = e.company;
  return (
    <>
      {data.sample && !data.mock && <p className="etf-sample">⚠ この{stock ? "銘柄" : "ETF"}のデータは合成サンプルです(実在の{stock ? "銘柄" : "ETF"}の実績ではありません)。</p>}
      <div className="head">
        <h2>{e.name} <span className="sub">{e.symbol} {e.currency}</span></h2>
        <div className="tags">
          <span className="tag">{e.group}</span>
          {stock && e.sector && <span className="tag" title={e.industry_en ? `業種(Yahoo Finance): ${e.industry_en}` : "業種(Yahoo Finance)"}>{e.sector}</span>}
          {e.category && <span className="tag" title="Yahoo Financeの分類(英語)">{e.category}</span>}
          {e.family && <span className="tag" title="運用会社">{e.family}</span>}
          {noDividends(e) && <span className="tag" title="金の現物など、分配金(配当・利息)を出さないETFです。利回り・目安・分配の成長は出せません">分配金なし</span>}
          {etfBuy(e) === "buy" && <span className="q-badge" title="利回りが、過去10年の週ごとの利回りの上位20%ライン(目安)以上で、直近の通年の分配も減っていません。利回りの位置だけの簡易判定で、割安を保証しません">買い時</span>}
          {etfBuy(e) === "check" && <span className="c-badge c-check" title="利回りは目安以上ですが、直近の通年の分配が減っています。利回りが、株価の下落や、分配の不安定さで高く出ている可能性があります">要確認</span>}
          {etfInZone(e) && <span className="c-badge c-increase" title="現在の利回りが、過去10年の週ごとの利回りの上位20%ライン(目安)以上です。割安とは限りません">利回り 目安以上</span>}
        </div>
      </div>
      {e.name_en && <p className="sub" lang="en">{e.name_en}</p>}
      {data.fx && (
        <p className="sub ccy-line">
          <span className="ccy-switch" role="group" aria-label="金額の通貨">
            {(["usd", "jpy"] as Ccy[]).map((c) => (
              <button key={c} type="button" className={money.ccy === c ? "on" : ""} aria-pressed={money.ccy === c} onClick={() => onCcy(c)}>
                {c === "usd" ? "ドル" : "円"}
              </button>
            ))}
          </span>
          {money.ccy === "jpy" && <> {data.fx.date}時点の1ドル={data.fx.rate.toFixed(2)}円。株価の推移・分配金・リターンは、その日の為替で換算した円建ての実績(為替差損益を含む)です。利回り(%)は、円のときは、円建て(分配金は受け取った日の為替、株価は月末の為替で換算)で、利回りの推移・平均・目安も、円建てで出し直しています。為替の動きの分だけ、ドル建てと違います。</>}
        </p>
      )}

      {/* 3つのグラフは、詳細の先頭に(広い画面では、横に3つ。スマホでは、縦に並ぶ) */}
      <div className="two charts">
        <Card title={`利回りの推移(過去${yShow.yield_years ?? "-"}年・${[freqLabel(yShow.yield_history ?? []), yy ? "円建て" : yen && !yLoading ? "ドル建て(円建ては、次の更新から)" : "ドル建て"].filter(Boolean).join("・")})`}>
          {yLoading ? <div className="skeleton" role="status" aria-live="polite">利回りの推移を読み込み中…</div>
            : yf.status === "error" ? <p className="hold-error" role="alert">利回りの推移を読み込めません。<button type="button" className="retry" onClick={yf.retry}>やり直す</button></p>
            : <YieldChart points={yShow.yield_history ?? []} avg={yShow.yield_avg} buyYield={yShow.buy_yield} />}
        </Card>
        <Card title={`年間の分配金(暦年・${unit})`}><BarChart rows={yen ? yen.annual_dividends : e.annual_dividends} digits={yen ? 0 : 2} /></Card>
        <Card title={`株価推移(${unit})`}><PriceChart points={yen ? yen.price_history : e.price_history} ma={tech?.ma} unit={unit} /></Card>
      </div>

      <div className="grid" style={{ margin: "12px 0" }}>
        <Kpi label={`株価(${md(m.price_date)}時点)`}>{money.price(m.price)}</Kpi>
        <Kpi label={`利回り(直近12か月${yen ? "・円建て" : ""})`}>{fmt(etfYield(e, money.ccy, money.rate), 2, "%")}{yen && <span className="v-sub">(ドル建て {fmt(m.yield, 2, "%")})</span>}</Kpi>
        <Kpi label="年間の分配金(直近12か月)">{yen ? (yen.ttm_dividend == null ? "-" : money.price(yen.ttm_dividend / money.rate)) : money.price(m.ttm_dividend)}</Kpi>
        <Kpi label="目安利回り">{fmt(yShow.buy_yield, 2, "%")}</Kpi>
        <Kpi label="目安株価">{yy ? (yy.buy_price == null ? "-" : money.price(yy.buy_price / money.rate)) : money.price(m.buy_price)}</Kpi>
        <Kpi label="目安まで">{yShow.to_buy_pct == null ? "-" : yShow.to_buy_pct <= 0 ? "目安以上" : `あと▲${yShow.to_buy_pct.toFixed(1)}%`}</Kpi>
        <Kpi label="利回り偏差値">{yShow.yield_dev == null ? "-" : <>{fmt(yShow.yield_dev, 0)}<span className="v-sub">(50=過去平均)</span></>}</Kpi>
        <Kpi label={`平均利回り(${yShow.yield_years ?? "-"}年)`}>{fmt(yShow.yield_avg, 2, "%")}</Kpi>
        <Kpi label="Yahooの利回り(参考)">{fmt(m.yield_yahoo, 2, "%")}</Kpi>
        <Kpi label="分配の成長(年率・5年)">{signed(m.div_cagr_5y)}</Kpi>
        <Kpi label="分配の成長(年率・3年)">{signed(m.div_cagr_3y)}</Kpi>
        <Kpi label="直近の年の分配の変化">{signed(m.div_chg_last)}</Kpi>
        <Kpi label="連続増配">{noDividends(e) ? "-" : `${m.increase_years}年`}</Kpi>
        <Kpi label="非減配">{noDividends(e) ? "-" : `${m.nocut_years}年`}</Kpi>
        <Kpi label="年間の分配回数">{m.payments_12m}回</Kpi>
        <Kpi label={`リターン(1年${yen ? "・円建て" : ""})`}>{signed(ret("ret_1y"))}</Kpi>
        <Kpi label={`リターン(3年・年率${yen ? "・円建て" : ""})`}>{signed(ret("ret_3y"))}</Kpi>
        <Kpi label={`リターン(5年・年率${yen ? "・円建て" : ""})`}>{signed(ret("ret_5y"))}</Kpi>
        <Kpi label="株価の変化(1年・分配金なし)">{signed(m.price_ret_1y)}</Kpi>
        <Kpi label="株価の変動(年率)">{fmt(m.volatility, 0, "%")}</Kpi>
        <Kpi label="高値からの下落(3年)">{fmt(m.drawdown_3y, 1, "%")}</Kpi>
        <Kpi label="最大下落(5年)">{fmt(m.max_drawdown_5y, 1, "%")}</Kpi>
        <Kpi label="株価位置(10年レンジ)">{m.price_pos == null ? "-" : `下から${m.price_pos}%`}</Kpi>
        <Kpi label="ベータ(3年)">{fmt(m.beta, 2)}</Kpi>
        {stock ? (
          <>
            <Kpi label="時価総額">{money.big(co?.market_cap)}</Kpi>
            <Kpi label="PER(実績)">{co?.per == null ? "-" : `${co.per.toFixed(1)}倍`}</Kpi>
            <Kpi label="PBR">{co?.pbr == null ? "-" : `${co.pbr.toFixed(2)}倍`}</Kpi>
            <Kpi label="ROE">{fmt(co?.roe, 1, "%")}</Kpi>
            <Kpi label="配当性向">{fmt(co?.payout, 1, "%")}</Kpi>
            <Kpi label="EPS(1株利益・実績)">{co?.eps == null ? "-" : money.price(co.eps)}</Kpi>
            <Kpi label="予想の年間配当(Yahoo)">{co?.fwd_dps == null ? "-" : money.price(co.fwd_dps)}</Kpi>
            <Kpi label="5年平均の利回り(Yahoo)">{fmt(co?.yield5y_avg, 2, "%")}</Kpi>
            <Kpi label="1日平均売買代金">{money.big(m.avg_turnover)}</Kpi>
          </>
        ) : (
          <>
            <Kpi label="経費率">{fmt(m.expense_ratio, 2, "%")}</Kpi>
            <Kpi label="純資産">{money.big(m.aum)}</Kpi>
            <Kpi label="1日平均売買代金">{money.big(m.avg_turnover)}</Kpi>
            <Kpi label="株式の比率">{fmt(m.stock_pct, 1, "%")}</Kpi>
            <Kpi label="保有銘柄の入れ替え(年)">{fmt(m.turnover_ratio, 0, "%")}</Kpi>
            <Kpi label="運用開始">{ymd(e.inception)}</Kpi>
          </>
        )}
        <Kpi label={`株価の履歴(${ymd(e.history_start)}〜)`}>{`${e.history_years}年`}</Kpi>
      </div>

      {group && <Card title={`グループ: ${group.name}`}><p style={{ margin: 0 }}>{group.note}</p></Card>}

      {e.jpy?.ret_parts && e.jpy.ret_parts.length > 0 && (
        <Card title="円建てリターンの内訳(年率)">
          <table className="fin parts">
            <thead><tr><th>期間</th><th className="n">株価の変化</th><th className="n">分配金</th><th className="n">為替</th><th className="n">円建て</th></tr></thead>
            <tbody>{e.jpy.ret_parts.map((p) => (
              <tr key={p.years}>
                <td>{p.years}年</td>
                <td className={`n${p.price < 0 ? " neg" : ""}`}>{signed(p.price)}</td>
                <td className="n">{noDividends(e) ? "-" : signed(p.dividend)}</td>
                <td className={`n${p.fx < 0 ? " neg" : ""}`}>{signed(p.fx)}</td>
                <td className={`n${p.total < 0 ? " neg" : ""}`}><b>{signed(p.total)}</b></td>
              </tr>
            ))}</tbody>
          </table>
          <p className="sub parts-note">
            円建てのリターンが、ドル建ての<b>株価の変化</b>、<b>分配金</b>を再投資した分、<b>為替</b>(プラスが円安、マイナスが円高)のどれで生まれたかを、年率で分けています。
            3つは掛け算(複利)で重なるので、足し算とは、少しずれます。ドル建てのリターンは、株価と分配金の2つを掛けたものです。
            {fxLevel(data.fx)?.tone === "weak" && " いまは、円安の高値圏です。円高に戻ると、為替の分が、マイナスに働きます。"}
          </p>
        </Card>
      )}

      {!stock && <div className="two">
        <Card title="業種の比率">
          {e.sectors.length === 0 ? <span className="sub">データなし</span> : (
            <div className="cats">
              {e.sectors.map((s) => (
                <div key={s.label} className="cat">
                  <span className="cat-l">{s.label}</span>
                  <div className="bar"><i style={{ width: `${(s.pct / sectorMax) * 100}%` }} /></div>
                  <span className="cat-v">{s.pct.toFixed(1)}%</span>
                </div>
              ))}
            </div>
          )}
        </Card>
        <Card title="組入上位(最大10銘柄)">
          {e.top_holdings.length === 0 ? <span className="sub">データなし</span> : (
            <table className="fin etf-hold">
              <thead><tr><th>ティッカー</th><th>名称</th><th className="n">比率</th></tr></thead>
              <tbody>{e.top_holdings.map((h) => (
                <tr key={h.symbol}><td>{h.symbol}</td><td lang="en">{h.name}</td><td className="n">{fmt(h.pct, 1, "%")}</td></tr>
              ))}</tbody>
            </table>
          )}
        </Card>
      </div>}
      {tech && <TechnicalCard t={tech} points={yen ? yen.price_history : e.price_history} unit={yen ? "円" : "ドル"} />}
      {e.description && (
        <div className="two">
          <Card title={stock ? "事業の概要(英語)" : "ファンドの概要(英語)"}>
            <p className="biz" lang="en" translate="yes">{e.description}</p>
            <p className="biz-note">Yahoo Financeの英文の説明です(日本語の説明は取得できません)。日本語で読むには、ブラウザの翻訳機能が使えます。</p>
          </Card>
        </div>
      )}
      <p className="sub">
        {stock
          ? "米国の個別株は、日本株のような総合スコアや優良の判定は、まだ付けていません(決算の数字を、日本株と同じ形では取っていないため)。利回りは"
          : "ETFには決算がないので、総合スコアや優良の判定は付けていません。利回りは"}、直近12か月の分配金 ÷ 株価(ドル建て・税引前)です。
        リターンは、分配金を再投資したとして計算した過去の実績で、将来を保証しません。ドル表示のリターンは為替の変動を含みません(円を選ぶと、円建てのリターンを出します)。米国の源泉税(通常10%)は、どちらも含みません。投資は自己責任で。
      </p>
    </>
  );
}
