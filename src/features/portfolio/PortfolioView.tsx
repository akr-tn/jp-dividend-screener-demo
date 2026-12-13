import { useMemo, useState, type ReactNode } from "react";
import type { EtfDataset, Stock } from "../../types";
import PieChart from "../../components/charts/PieChart";
import { fxLevel } from "../../lib/etf";
import { colorOf } from "../../lib/pie";
import { fmt, jpy, price, usd } from "../../lib/format";
import {
  buildPortfolio, JP_TAX, MAX_AMOUNT, PORTFOLIO_TYPES, sizePortfolio, summarize, TYPE_INFO, US_TAX_EFFECTIVE,
  type Holding, type Market, type PortfolioPrefs, type PortfolioType, type Share, type SizedHolding,
} from "../../lib/portfolio";

interface Props {
  stocks: Stock[];
  etfs: EtfDataset | null;
  etfError: string | null;
  prefs: PortfolioPrefs;
  onPrefs: (p: PortfolioPrefs) => void;
  onOpen: (code: string) => void;
  onOpenEtf: (symbol: string) => void;
}

const AMOUNT_CHOICES = [100, 300, 500, 1000];   // 万円

function Kpi({ label, children, sub }: { label: string; children: ReactNode; sub?: string }) {
  return <div className="kpi"><div className="l">{label}</div><div className="v">{children}</div>{sub && <div className="sub">{sub}</div>}</div>;
}

/** 比率を、円グラフと、色つきの一覧(棒つき)で出す。小さい項目は、円グラフでは「その他」のグレーにまとまる */
function Bars({ title, rows }: { title: string; rows: Share[] }) {
  if (!rows.length) return null;
  const colors = colorOf(rows);
  return (
    <div className="card">
      <h3>{title}</h3>
      <div className="pf-pie">
        <PieChart rows={rows} label={title} />
        <div className="pf-bars">
          {rows.map((r) => (
            <div className="pf-bar" key={r.label}>
              <span className="pf-bar-l"><i className="pf-sw" style={{ background: colors.get(r.label) }} />{r.label}</span>
              <span className="pf-bar-t"><i style={{ width: `${Math.max(2, r.weight * 100)}%`, background: colors.get(r.label) }} /></span>
              <b>{(r.weight * 100).toFixed(r.weight < 0.1 ? 1 : 0)}%</b>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Item({ it, fx, actual, onOpen }: { it: SizedHolding; fx: number | null; actual: number | null; onOpen: () => void }) {
  const h: Holding = it.holding;
  const isEtf = h.kind === "etf";
  const unit = isEtf ? "口" : "株";
  return (
    <div className="pf-item">
      <div className="pf-head">
        <div className="pf-title">
          <button className="pf-name" onClick={onOpen} title="詳細を開く">{h.name}</button>
          <span className="sub">{h.id} ・ {h.tag}</span>
        </div>
        <div className="pf-w" title="目標の比率">{(h.weight * 100).toFixed(1)}%
          {actual != null && Math.abs(actual - h.weight) > 0.01 && <small>実際 {(actual * 100).toFixed(1)}%</small>}
        </div>
      </div>
      <div className="pf-nums">
        <div><span className="l">株価</span>{isEtf ? `${usd(h.price)}${fx && h.price != null ? `(${jpy(h.price * fx)})` : ""}` : price(h.price)}</div>
        <div><span className="l">買う数</span>{it.shares > 0 ? `${it.shares.toLocaleString("ja-JP")}${unit}` : "買えません"}</div>
        <div><span className="l">金額</span>{it.shares > 0 ? jpy(it.cost) : "-"}</div>
        <div><span className="l">利回り</span>{fmt(h.yield, 2, "%")}</div>
        <div><span className="l">年間配当(税引前)</span>{it.shares > 0 && h.dps != null ? jpy(it.dividend) : "-"}</div>
      </div>
      <div className="pf-chips">{h.reasons.map((r) => <span className="pf-chip" key={r}>{r}</span>)}</div>
    </div>
  );
}

/** おすすめポートフォリオ。日本株と米国ETFを別々に、3つの型で出す。投資額を入れると、買う数と配当の見込みも出す */
export default function PortfolioView({ stocks, etfs, etfError, prefs, onPrefs, onOpen, onOpenEtf }: Props) {
  const { market, type, amount } = prefs;
  const [text, setText] = useState(() => String(amount / 10000));
  const set = (p: Partial<PortfolioPrefs>) => onPrefs({ ...prefs, ...p });
  const setAmountMan = (man: number) => { setText(String(man)); set({ amount: man * 10000 }); };
  const onAmount = (v: string) => {
    setText(v);
    const n = Number(v);
    if (Number.isFinite(n) && n > 0) set({ amount: Math.min(Math.round(n * 10000), MAX_AMOUNT) });
  };

  const pf = useMemo(() => buildPortfolio(market, type, stocks, etfs), [market, type, stocks, etfs]);
  const fx = etfs?.fx?.rate ?? null;
  const sizing = useMemo(() => (pf ? sizePortfolio(pf, amount, fx) : null), [pf, amount, fx]);
  const sum = useMemo(() => (pf ? summarize(pf) : null), [pf]);
  const fxl = fxLevel(etfs?.fx);

  const marketBtn = (m: Market, label: string) => (
    <button className={market === m ? "on" : ""} aria-pressed={market === m} onClick={() => set({ market: m })}>{label}</button>
  );
  const typeBtn = (t: PortfolioType) => (
    <button key={t} className={"pf-type" + (type === t ? " on" : "")} aria-pressed={type === t} onClick={() => set({ type: t })}>
      <b>{TYPE_INFO[t].label}</b><span>{TYPE_INFO[t].summary}</span>
    </button>
  );

  let body: ReactNode;
  if (market === "us" && etfError) body = <p className="empty">{etfError}</p>;
  else if (!pf || !sizing || !sum) body = <p className="empty">読み込み中…</p>;
  else if (!pf.holdings.length) body = <p className="empty">条件を満たす銘柄がありませんでした。</p>;
  else {
    const isUs = market === "us";
    body = (
      <>
        {isUs && etfs?.sample && !etfs.mock && <p className="etf-sample">⚠ このETFのデータは合成サンプルです(実在のETFの実績ではありません)。</p>}
        <div className="grid pf-kpis">
          <Kpi label="銘柄数">{sum.count}</Kpi>
          <Kpi label="平均利回り(比率で加重)">{fmt(sum.avgYield, 2, "%")}</Kpi>
          <Kpi label="年間配当(税引前)" sub={`${fmt(sizing.yieldOnCost, 2, "%")} / 投資額あたり`}>{jpy(sizing.dividend)}</Kpi>
          <Kpi label="年間配当(税引後の目安)" sub={isUs ? `税 約${(US_TAX_EFFECTIVE * 100).toFixed(1)}%` : `税 ${(JP_TAX * 100).toFixed(3)}%`}>{jpy(sizing.dividendAfterTax)}</Kpi>
          <Kpi label="買う金額の合計" sub={`残り ${jpy(sizing.cash)}`}>{jpy(sizing.invested)}</Kpi>
          {isUs
            ? <><Kpi label="平均の経費率">{fmt(sum.avgExpense, 2, "%")}</Kpi><Kpi label="平均の5年リターン(年率)">{fmt(sum.avgRet5, 1, "%")}</Kpi></>
            : <><Kpi label="平均の総合スコア">{fmt(sum.avgScore, 0, "点")}</Kpi><Kpi label="平均の非減配">{fmt(sum.avgNocut, 0, "年")}</Kpi></>}
        </div>

        {isUs && fx != null && (
          <p className="sub pf-fx">
            為替: 1ドル = {fx.toFixed(2)}円{fxl ? `(${fxl.label}。取得期間の中で、円安のほうから上位${fxl.top}%)` : ""}。ドル建てのETFは、円に直すと、為替で増減します。
          </p>
        )}

        <h3 className="pf-h">提案する銘柄</h3>
        <div className="pf-list">
          {sizing.items.map((it) => (
            <Item key={it.holding.id} it={it} fx={fx} actual={sizing.invested > 0 ? it.cost / sizing.invested : null} onOpen={() => (it.holding.kind === "etf" ? onOpenEtf(it.holding.id) : onOpen(it.holding.id))} />
          ))}
        </div>

        <h3 className="pf-h">全体の構成</h3>
        <div className="two">
          {/* 比率がすべて同じ(日本株は均等)なら、円グラフに情報がないので出さない */}
          {pf.holdings.some((h) => Math.abs(h.weight - pf.holdings[0].weight) > 1e-9) &&
            <Bars title="銘柄の比率" rows={pf.holdings.map((h) => ({ label: h.kind === "etf" ? h.id : h.name, weight: h.weight }))} />}
          <Bars title={isUs ? "グループの比率" : "業種の比率"} rows={sum.byTag} />
          {isUs ? <Bars title="役割の比率" rows={rolesOf(pf.holdings)} /> : (
            <>
              <Bars title="規模の比率" rows={sum.bySize} />
              <Bars title="景気区分の比率" rows={sum.byStyle} />
            </>
          )}
        </div>

        <ul className="sub pf-notes">
          {pf.notes.map((n) => <li key={n}>{n}</li>)}
          {!isUs && <li>日本株は、100株単位で買います。投資額が小さいと、株価の高い銘柄は、買えないか、比率が目標とずれます(端数は、現金として残します)。</li>}
          <li>
            配当の見込みは、直近12か月の実績で、将来は保証されません。{isUs
              ? `税引後は概算で、米国で10%引かれたあとに、日本の税(${(JP_TAX * 100).toFixed(3)}%)がかかるとして、約${(US_TAX_EFFECTIVE * 100).toFixed(1)}%です。確定申告の外国税額控除や、NISAは、考えていません。`
              : `税引後は概算で、${(JP_TAX * 100).toFixed(3)}%です。NISAは、考えていません。`}
          </li>
          <li>機械的な組み合わせの例で、投資の助言ではありません。過去の実績は、将来を保証しません。投資は、自己責任でお願いします。</li>
        </ul>
      </>
    );
  }

  return (
    <div className="pf">
      <div className="pf-controls">
        <div className="layout-toggle" role="group" aria-label="対象">{marketBtn("jp", "日本株")}{marketBtn("us", "米国ETF")}</div>
        <label className="pf-amount">投資額
          <input type="number" min="1" step="10" inputMode="numeric" value={text} onChange={(e) => onAmount(e.target.value)} />万円
        </label>
        <span className="pf-choices">
          {AMOUNT_CHOICES.map((a) => <button key={a} className={amount === a * 10000 ? "on" : ""} onClick={() => setAmountMan(a)}>{a}万</button>)}
        </span>
      </div>
      <div className="pf-types" role="group" aria-label="型">{PORTFOLIO_TYPES.map(typeBtn)}</div>
      {body}
    </div>
  );
}

function rolesOf(hs: Holding[]): Share[] {
  const m = new Map<string, number>();
  for (const h of hs) if (h.role) m.set(h.role.replace(/\(.*\)$/, ""), (m.get(h.role.replace(/\(.*\)$/, "")) ?? 0) + h.weight);
  return [...m.entries()].map(([label, weight]) => ({ label, weight })).sort((a, b) => b.weight - a.weight);
}
