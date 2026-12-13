import PieChart from "../../components/charts/PieChart";
import { colorOf, type Share } from "../../lib/pie";

/** 比率を、円グラフと、色つきの一覧(棒つき)で出す。小さい項目は、円グラフでは「その他」のグレーにまとまる */
export default function Bars({ title, rows }: { title: string; rows: Share[] }) {
  if (!rows.length) return null;
  const total = rows.reduce((a, r) => a + r.weight, 0);
  if (!(total > 0)) return null;
  const shown = rows.map((r) => ({ label: r.label, weight: r.weight / total }));
  const colors = colorOf(shown);
  return (
    <div className="card">
      <h3>{title}</h3>
      <div className="pf-pie">
        <PieChart rows={shown} label={title} />
        <div className="pf-bars">
          {shown.map((r) => (
            <div className="pf-bar" key={r.label}>
              <span className="pf-bar-l" title={r.label}><i className="pf-sw" style={{ background: colors.get(r.label) }} />{r.label}</span>
              <span className="pf-bar-t"><i style={{ width: `${Math.max(2, r.weight * 100)}%`, background: colors.get(r.label) }} /></span>
              <b>{(r.weight * 100).toFixed(r.weight < 0.1 ? 1 : 0)}%</b>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
