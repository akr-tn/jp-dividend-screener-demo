import type { ReactNode } from "react";
import type { Stock } from "../types";
import { fmt, price, yen } from "../format";
import { BarChart, LineChart } from "./Charts";

function Kpi({ label, children }: { label: string; children: ReactNode }) {
  return <div className="kpi"><div className="l">{label}</div><div className="v">{children}</div></div>;
}

export default function StockDetail({ stock: s, onBack }: { stock: Stock; onBack: () => void }) {
  const m = s.metrics, g = s.signal;
  return (
    <section>
      <button className="back" onClick={onBack}>← 一覧へ</button>
      <div className="head">
        <h2>{s.name} <span className="sub">{s.code} {s.sector ?? ""}</span></h2>
        <div><span className="score">{g.score}</span> <span className={`badge b-${g.label}`}>{g.label}</span></div>
      </div>

      <div className="grid" style={{ margin: "12px 0" }}>
        <Kpi label="株価">{price(m.price)}</Kpi>
        <Kpi label="配当利回り">{fmt(m.yield, 2, "%")}</Kpi>
        <Kpi label="年間配当(直近12ヶ月)">{fmt(m.ttm_dividend, 1, "円")}</Kpi>
        <Kpi label="連続増配">{m.increase_years}年</Kpi>
        <Kpi label="非減配">{m.nocut_years}年</Kpi>
        <Kpi label="配当性向">{fmt(m.payout, 0, "%")}</Kpi>
        <Kpi label="PER">{fmt(m.per, 1)}</Kpi>
        <Kpi label="PBR">{fmt(m.pbr, 2)}</Kpi>
        <Kpi label="ROE">{fmt(m.roe, 1, "%")}</Kpi>
        <Kpi label="営業利益率">{fmt(m.op_margin, 1, "%")}</Kpi>
        <Kpi label="売上成長">{fmt(m.revenue_growth, 1, "%")}</Kpi>
        <Kpi label="利益成長">{fmt(m.earnings_growth, 1, "%")}</Kpi>
      </div>

      <div className="two">
        <div className="card">
          <h3>買い時の根拠</h3>
          <ul className="reasons">
            {g.reasons.map((r, i) => <li key={i} className={r.ok ? "" : "ng"}>{r.text}</li>)}
          </ul>
          <div className="sub" style={{ marginTop: 6 }}>スコア70以上=買い時 / 50以上=検討 / 未満=様子見(目安)</div>
        </div>
        <div className="card">
          <h3>配当方針</h3>
          <p style={{ margin: 0 }}>{s.policy || "未登録"}</p>
          <div className="sub" style={{ marginTop: 6 }}>tickers.json で手動管理。最新はIR資料で確認してください。</div>
        </div>
      </div>

      <div className="two">
        <div className="card"><h3>配当利回りの推移(5年・月末)</h3><LineChart points={s.yield_history} avg={m.yield_avg5} unit="%" /></div>
        <div className="card"><h3>1株当たり年間配当</h3><BarChart rows={s.annual_dividends} /></div>
      </div>

      <div className="two">
        <div className="card"><h3>株価推移</h3><LineChart points={s.price_history} /></div>
        <div className="card">
          <h3>業績(年次)</h3>
          {s.financials.length ? (
            <table className="fin">
              <thead><tr><th>年度</th><th className="n">売上高</th><th className="n">営業利益</th><th className="n">純利益</th><th className="n">EPS</th></tr></thead>
              <tbody>
                {s.financials.map((r) => (
                  <tr key={r.year}>
                    <td>{r.year}</td><td className="n">{yen(r.revenue)}</td><td className="n">{yen(r.op_income)}</td>
                    <td className="n">{yen(r.net_income)}</td><td className="n">{fmt(r.eps, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <span className="sub">取得できませんでした</span>}
        </div>
      </div>
    </section>
  );
}
