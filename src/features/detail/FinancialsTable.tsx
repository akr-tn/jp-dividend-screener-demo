import type { Financial } from "../../types";
import { fmt, yen } from "../../lib/format";

export default function FinancialsTable({ rows }: { rows: Financial[] }) {
  if (!rows.length) return <span className="sub">取得できませんでした</span>;
  return (
    <table className="fin">
      <thead>
        <tr><th>年度</th><th className="n">売上高</th><th className="n">営業利益</th><th className="n">純利益</th><th className="n">EPS</th></tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.year}>
            <td>{r.year}</td><td className="n">{yen(r.revenue)}</td><td className="n">{yen(r.op_income)}</td>
            <td className="n">{yen(r.net_income)}</td><td className="n">{fmt(r.eps, 1)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
