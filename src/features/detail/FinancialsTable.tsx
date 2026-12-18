import type { Financial } from "../../types";
import { fmt, yen } from "../../lib/format";

export default function FinancialsTable({ rows }: { rows: Financial[] }) {
  if (!rows.length) return <span className="sub">取得できませんでした</span>;
  const calc = rows.some((r) => r.eps_calc && r.eps != null);
  return (
    <>
    <table className="fin">
      <thead>
        <tr><th>年度</th><th className="n">売上高</th><th className="n">営業利益</th><th className="n">純利益</th><th className="n">EPS</th></tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.year}>
            <td>{r.year}</td><td className="n">{yen(r.revenue)}</td><td className="n">{yen(r.op_income)}</td>
            <td className="n">{yen(r.net_income)}</td><td className="n">{fmt(r.eps, 1)}{r.eps_calc && r.eps != null ? <sup title="純利益÷株式数で補った値">※</sup> : null}</td>
          </tr>
        ))}
      </tbody>
    </table>
    {calc && <p className="sub" style={{ margin: "6px 0 0" }}>※ EPSが取れない期は、純利益÷発行済み株式数で補っています。株式分割をまたぐ期は、ずれることがあります。</p>}
    </>
  );
}
