import type { Point, Technical } from "../../types";
import { fmt } from "../../lib/format";
import MacdChart from "../../components/charts/MacdChart";

const TREND_TONE: Record<string, string> = { up: "good", down: "bad", mixed: "mut" };
const TREND_LABEL: Record<string, string> = { up: "上昇傾向", down: "下降傾向", mixed: "もみあい・転換中" };

/** RSI(14日)の水準のひとこと。30以下=売られすぎ、70以上=買われすぎ、が、よく使われる目安 */
export function rsiNote(v: number | null | undefined): string {
  if (v == null) return "-";
  return v <= 30 ? "売られすぎ寄り(30以下)" : v >= 70 ? "買われすぎ寄り(70以上)" : "30〜70の間(中間)";
}

/** 線からの乖離の見出し(+は線より上、−は線より下) */
function dev(v: number | null): string {
  return v == null ? "-" : `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`;
}

const fmtPx = (v: number | null | undefined) => (v == null ? "-" : v >= 1000 ? Math.round(v).toLocaleString("ja-JP") : v.toFixed(1));

/**
 * テクニカル(移動平均線からの乖離・RSI・MACD・トレンドの並び)。日足の終値から計算した、参考の表示。
 * 買い時の判定・点数には使いません(売買の時期を見る短期の指標で、このアプリの目的=長期で持てる優良高配当株を選ぶこと、とは別のため)。
 * 記録だけは残していて、あとで、効くかを確かめます。
 */
export default function TechnicalCard({ t, rsi, points, unit = "" }: { t: Technical; rsi?: number | null; points: Point[]; unit?: string }) {
  const n = t.now;
  const rsiV = n.rsi14 ?? rsi;
  const macdDates = t.macd.n > 1 ? points.slice(-t.macd.n).map((p) => p[0]) : [];
  const macdOk = macdDates.length === t.macd.macd.length;
  return (
    <div className="card tech-card">
      <h3>テクニカル(参考)</h3>
      {n.trend && (
        <p className="tech-trend">
          <span className={`c-badge tech-${TREND_TONE[n.trend]}`}>{TREND_LABEL[n.trend]}</span>
          <span className="sub">{n.trend_note}。株価は、{n.lines}本の線のうち{n.above}本の上にあります。</span>
        </p>
      )}
      <div className="tech-grid">
        <div>
          <table className="tech-table">
            <thead><tr><th>移動平均線(日足)</th><th>線の値</th><th>線からの乖離</th></tr></thead>
            <tbody>
              {([["25日線", n.ma25, n.dev25], ["75日線", n.ma75, n.dev75], ["200日線", n.ma200, n.dev200]] as const).map(([label, v, d]) => (
                <tr key={label}><th scope="row">{label}</th><td>{fmtPx(v)}{v != null && unit}</td><td className={d == null ? "" : d >= 0 ? "tech-up" : "tech-dn"}>{dev(d)}</td></tr>
              ))}
            </tbody>
          </table>
          <div className="grid tech-kpis">
            <div className="kpi"><div className="l">RSI(14日)</div><div className="v">{fmt(rsiV, 0)}<span className="v-sub">({rsiNote(rsiV)})</span></div></div>
            <div className="kpi"><div className="l">MACD</div><div className="v">{fmt(n.macd, 2)}<span className="v-sub">(シグナル {fmt(n.signal, 2)}・差 {fmt(n.hist, 2)})</span></div></div>
            <div className="kpi"><div className="l">MACDの状態</div><div className="v tech-state">{n.state}{n.macd != null && <span className="v-sub">(MACDは、0の{n.macd >= 0 ? "上" : "下"})</span>}</div></div>
          </div>
        </div>
        {macdOk && (
          <div className="tech-chart">
            <h4 className="tech-h">MACDの推移(週足・直近約2年)</h4>
            <MacdChart dates={macdDates} macd={t.macd.macd} signal={t.macd.signal} hist={t.macd.hist} />
            <ul className="yl-legend" aria-label="MACDの凡例">
              <li><span className="sw" style={{ background: "var(--acc)" }} />MACD(12日と26日の指数移動平均の差)</li>
              <li><span className="sw" style={{ background: "var(--warn)" }} />シグナル(MACDの9日の指数移動平均)</li>
              <li><span className="sw" style={{ background: "var(--good)" }} />棒=MACD−シグナル(プラスは緑、マイナスは赤)</li>
            </ul>
          </div>
        )}
      </div>
      <p className="sub yl-note">
        線から大きく離れた株価は、平均に戻りやすいと見る人が多い一方、強い上昇・下落の局面では、離れたまま続くこともあります。
        MACDがシグナルを下から上へ抜けるのがゴールデンクロス(上向きの転換)、上から下へ抜けるのがデッドクロス(下向きの転換)で、どちらも、だましが多い指標です。
        日足の終値(配当落ち・株式分割の調整なし)から、前日までのデータで計算しています。
        <b>買い時の判定・点数には使っていません。</b>売買の時期を見る短期の指標で、長期で持てる優良な高配当株を選ぶ目的とは別のためです。記録は残していて、あとで、効くかを確かめます。
      </p>
    </div>
  );
}
