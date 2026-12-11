import type { EtfFx } from "../../types";
import { fxLevel } from "../../lib/etf";
import LineChart from "../../components/charts/LineChart";

/** プラスが円安、マイナスが円高 */
const dir = (v: number): string => (v >= 0 ? "円安" : "円高");

/** ドル円の水準。取得できた期間の中で、いまの為替が、円安のほうから何番目あたりか。水準のデータがなければ出さない */
export default function FxCard({ fx }: { fx: EtfFx | null }) {
  const lv = fxLevel(fx);
  if (!fx || !lv || fx.avg == null || fx.dev_pct == null || fx.years == null) return null;
  const pos = fx.percentile != null && fx.percentile >= 100 ? "期間中でいちばんの円安です" : `円安のほうから、上位${lv.top}%です`;
  return (
    <div className={`fx-card fx-${lv.tone}`}>
      <div className="fx-head">
        <b>為替(ドル円)</b>
        <span className="fx-rate">1ドル = {fx.rate.toFixed(2)}円</span>
        <span className={`c-badge c-fx-${lv.tone}`} title={lv.note}>{lv.label}</span>
        <span className="sub">{fx.date}時点</span>
      </div>
      <p className="sub fx-text">
        過去{fx.years}年の中で、{pos}(最高 {fx.max?.toFixed(1)}円・最安 {fx.min?.toFixed(1)}円)。
        期間の平均 {fx.avg.toFixed(1)}円より、{Math.abs(fx.dev_pct).toFixed(1)}%の{dir(fx.dev_pct)}です。
        {fx.chg_1y != null && <>1年前からは、{Math.abs(fx.chg_1y).toFixed(1)}%の{dir(fx.chg_1y)}に動きました。</>}
        {lv.note}
      </p>
      {fx.chart && fx.chart.length > 1 && (
        <details className="fx-chart">
          <summary>為替の推移を見る</summary>
          <LineChart points={fx.chart} lines={[{ value: fx.avg, label: "平均" }]} unit="円" />
        </details>
      )}
    </div>
  );
}

