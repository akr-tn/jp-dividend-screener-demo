import { Fragment, useRef } from "react";
import type { Stock } from "../../types";
import { useDragScroll } from "../../hooks/useDragScroll";
import { useStickyHeader } from "../../hooks/useStickyHeader";
import type { SortKey } from "../../lib/stocks";
import { columnFor, MID_ONLY, VIEW_COLUMNS, WIDE_ONLY, XWIDE_ONLY, type Ctx, type Layout } from "./columns";

interface Props extends Ctx {
  rows: Stock[];
  layout: Layout;
  onSort: (key: SortKey) => void;
  onOpen: (code: string) => void;
}

/** かんたん表示の、広い画面(1200px以上)だけの列のクラス(wide-only) */
const tier = (layout: Layout, k: SortKey): string =>
  layout === "simple" ? (WIDE_ONLY.has(k) ? "wide-only" : MID_ONLY.has(k) ? "mid-only" : "") : XWIDE_ONLY.has(k) ? "xwide-only" : "";

export default function StockTable({ rows, layout, priceDate, favs, held, alerts, divBasis, onSort, onToggleFav, onOpen }: Props) {
  const keys = VIEW_COLUMNS[layout];
  const ctx: Ctx = { priceDate, favs, held, onToggleFav, alerts, divBasis };
  const wrap = useDragScroll<HTMLDivElement>();
  const head = useRef<HTMLDivElement>(null);
  useStickyHeader(wrap, head);
  return (
    <>
    <div className="sticky-head" ref={head} />   {/* 横にスクロールする表の、固定する見出し(useStickyHeader が、中身を作る) */}
    <div className="table-wrap" ref={wrap}>
      <table className={layout}>
        {/* 列の幅は固定にする(表示する行で幅が変わって、表が揺れないように) */}
        <colgroup>
          {keys.map((k) => <col key={k} className={`col-${k} ${tier(layout, k)}`.trim()} />)}
        </colgroup>
        <thead>
          <tr>
            {keys.map((k) => {
              const c = columnFor(k);
              const wide = tier(layout, k);
              return (
                <th key={k} className={[c.numeric ? "n" : "", k === "stock" ? "stock-cell" : "", k === "code" ? "code-cell" : "", k === "fav" ? "fav-cell" : "", wide].filter(Boolean).join(" ") || undefined} title={c.title} onClick={() => onSort(k)}>
                  {c.label.split("|").map((part, i) => (i === 0 ? part : <Fragment key={i}><wbr />{part}</Fragment>))}
                  {c.sub?.(ctx)}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.code} onClick={() => onOpen(s.code)}>
              {keys.map((k) => {
                const c = columnFor(k);
                const cls = [c.numeric ? "n" : "", c.cls?.(s, ctx) ?? "", tier(layout, k)].filter(Boolean).join(" ");
                // お気に入りの列は、セルのどこを押しても切り替える(星が小さくて押しにくいため)。詳細は開かない
                const onClick = k === "fav" ? (e: React.MouseEvent) => { e.stopPropagation(); onToggleFav(s.code); } : undefined;
                return <td key={k} className={cls || undefined} title={k === "fav" ? undefined : c.title} onClick={onClick}>{c.render(s, ctx)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && <p className="empty">該当する銘柄がありません</p>}
    </div>
    </>
  );
}
