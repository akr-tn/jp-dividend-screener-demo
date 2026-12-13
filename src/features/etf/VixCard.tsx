import type { EtfVix } from "../../types";
import { VIX_LEVELS, vixLevel } from "../../lib/etf";
import LineChart from "../../components/charts/LineChart";

/** VIX指数(米国株の恐怖指数)。いまの値と、取得できた期間の中での位置。参考の表示で、買い時・要確認の判定には使わない */
export default function VixCard({ vix }: { vix: EtfVix | null | undefined }) {
  const lv = vixLevel(vix);
  if (!vix || !lv) return null;
  const top = Math.max(1, 100 - vix.percentile);
  const pos = vix.percentile >= 100 ? "期間中でいちばん高い(不安が強い)値です" : vix.percentile <= 1 ? "期間中でいちばん低い(落ち着いた)値です" : `高いほうから、上位${top}%です`;
  return (
    <div className={`fx-card vix-card vix-${lv.tone}`}>
      <div className="fx-head">
        <b>VIX指数(米国株の恐怖指数)</b>
        <span className="fx-rate">{vix.value.toFixed(2)}</span>
        <span className={`c-badge c-vix-${lv.tone}`} title={lv.note}>{lv.label}</span>
        <span className="sub">{vix.date}時点</span>
      </div>
      <p className="sub fx-text">
        過去{vix.years}年の中で、{pos}(最高 {vix.max.toFixed(1)}・最低 {vix.min.toFixed(1)}・平均 {vix.avg.toFixed(1)}・中央値 {vix.median.toFixed(1)})。
        {vix.chg_1y != null && <>1年前からは、{Math.abs(vix.chg_1y).toFixed(1)}ポイント{vix.chg_1y >= 0 ? "上がりました" : "下がりました"}。</>}
        {lv.note}
        <span className="vix-ref">(参考の表示です。買い時・要確認の判定には使っていません。)</span>
      </p>
      <details className="fx-chart vix-levels-box">
        <summary>VIXの水準の目安を見る</summary>
        <p className="sub vix-note">(30日予想変動幅は、VIX÷√12で出した、約68%の確率で収まる幅の目安です。範囲を超えることもあります。)</p>
        <ul className="vix-levels">
          {VIX_LEVELS.map((l) => (
            <li key={l.tone} className={l.tone === lv.tone ? "now" : ""}>
              <span className={`c-badge c-vix-${l.tone}`}>{l.label}</span>
              <b>{l.range}</b>
              <span className="sub"><i className="vix-move">30日予想変動幅 約{l.move}</i> {l.history}{l.tone === lv.tone && " ← いま"}</span>
            </li>
          ))}
        </ul>
      </details>
      {vix.chart.length > 1 && (
        <details className="fx-chart">
          <summary>VIXの推移を見る</summary>
          <LineChart points={vix.chart} lines={[{ value: 40, label: "40(パニック)" }, { value: 30, label: "30(強い警戒)" }, { value: 20, label: "20(警戒)" }, { value: vix.median, label: "中央値" }]} unit="" />
        </details>
      )}
    </div>
  );
}
