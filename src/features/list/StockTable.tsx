import type { Stock } from "../../types";
import type { SortKey } from "../../lib/stocks";
import { columnFor, VIEW_COLUMNS, WIDE_ONLY, type Ctx, type Layout } from "./columns";

interface Props extends Ctx {
  rows: Stock[];
  layout: Layout;
  onSort: (key: SortKey) => void;
  onOpen: (code: string) => void;
}

export default function StockTable({ rows, layout, priceDate, favs, onSort, onToggleFav, onOpen }: Props) {
  const keys = VIEW_COLUMNS[layout];
  const ctx: Ctx = { priceDate, favs, onToggleFav };
  return (
    <div className="table-wrap">
      <table className={layout}>
        <thead>
          <tr>
            {keys.map((k) => {
              const c = columnFor(k);
              const wide = layout === "simple" && WIDE_ONLY.has(k);
              return (
                <th key={k} className={[c.numeric ? "n" : "", k === "stock" ? "stock-cell" : "", k === "code" ? "code-cell" : "", k === "fav" ? "fav-cell" : "", wide ? "wide-only" : ""].filter(Boolean).join(" ") || undefined} title={c.title} onClick={() => onSort(k)}>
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
                const cls = [c.numeric ? "n" : "", c.cls?.(s) ?? "", layout === "simple" && WIDE_ONLY.has(k) ? "wide-only" : ""].filter(Boolean).join(" ");
                // お気に入りの列は、セルのどこを押しても切り替える(星が小さくて押しにくいため)。詳細は開かない
                const onClick = k === "fav" ? (e: React.MouseEvent) => { e.stopPropagation(); onToggleFav(s.code); } : undefined;
                return <td key={k} className={cls || undefined} title={k === "fav" ? undefined : c.title} onClick={onClick}>{c.render(s, ctx)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
