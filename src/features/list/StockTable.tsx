import type { Stock } from "../../types";
import type { SortKey } from "../../lib/stocks";
import { columnFor, VIEW_COLUMNS, type Ctx, type View } from "./columns";

interface Props extends Ctx {
  rows: Stock[];
  view: View;
  onSort: (key: SortKey) => void;
  onOpen: (code: string) => void;
}

export default function StockTable({ rows, view, priceDate, favs, onSort, onToggleFav, onOpen }: Props) {
  const keys = VIEW_COLUMNS[view];
  const ctx: Ctx = { priceDate, favs, onToggleFav };
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {keys.map((k) => {
              const c = columnFor(k);
              return (
                <th key={k} className={c.numeric ? "n" : undefined} title={c.title} onClick={() => onSort(k)}>
                  {c.label}
                  {c.sub?.(ctx)}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && <tr><td colSpan={keys.length}>該当する銘柄がありません</td></tr>}
          {rows.map((s) => (
            <tr key={s.code} onClick={() => onOpen(s.code)}>
              {keys.map((k) => {
                const c = columnFor(k);
                const cls = [c.numeric ? "n" : "", c.cls?.(s) ?? ""].filter(Boolean).join(" ");
                return <td key={k} className={cls || undefined} title={c.title}>{c.render(s, ctx)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
