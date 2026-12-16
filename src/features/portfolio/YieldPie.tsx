import PieChart from "../../components/charts/PieChart";
import { NO_YIELD_LABEL, type YieldBand } from "../../lib/holdings";

/** 利回りの帯ごとの、評価額の比率を、円グラフと一覧で出す(帯は、利回りの低い→高い順。配当のデータがない銘柄は「データなし」) */
export default function YieldPie({ title, note, bands }: { title: string; note: string; bands: YieldBand[] }) {
  const total = bands.reduce((a, b) => a + b.weight, 0);
  if (!(total > 0)) return null;
  const rows = bands.filter((b) => b.weight > 0);
  if (rows.length === 1 && rows[0].label === NO_YIELD_LABEL) return null;   // 利回りを出せた銘柄が、1つもない
  return (
    <div className="card">
      <h3>{title}</h3>
      <div className="pf-pie">
        <PieChart ordered={rows.map((b) => ({ label: b.label, weight: b.weight, color: b.color }))} label={title} />
        <div className="pf-bars">
          {rows.map((b) => {
            const w = b.weight / total;
            return (
              <div className="pf-bar pf-ybar" key={b.label} title={b.names.join("、")}>
                <span className="pf-bar-l"><i className="pf-sw" style={{ background: b.color }} />{b.label}<span className="sub"> {b.count}銘柄</span></span>
                <span className="pf-bar-t"><i style={{ width: `${Math.max(2, w * 100)}%`, background: b.color }} /></span>
                <b>{(w * 100).toFixed(w < 0.1 ? 1 : 0)}%</b>
              </div>
            );
          })}
        </div>
      </div>
      <p className="sub yl-note">{note}</p>
    </div>
  );
}
