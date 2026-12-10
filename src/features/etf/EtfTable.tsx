import type { ReactNode } from "react";
import type { Etf } from "../../types";
import { bigUsd, fmt, usd } from "../../lib/format";
import { etfInZone, type EtfSortDir, type EtfSortKey } from "../../lib/etf";

const signed = (v: number | null | undefined, d = 1): string => (v == null ? "-" : (v > 0 ? "+" : "") + v.toFixed(d) + "%");

interface Col {
  key: EtfSortKey;
  label: ReactNode;
  title?: string;
  numeric?: boolean;
  /** 見出しと、すべての行に付けるクラス */
  cls?: string;
  /** 行ごとに変わるクラス(緑・赤など) */
  rowCls?: (e: Etf) => string;
  render: (e: Etf) => ReactNode;
}

const COLS: Col[] = [
  { key: "symbol", label: "コード", title: "ティッカー(米国の銘柄コード)", cls: "code-cell", render: (e) => e.symbol },
  { key: "name", label: "名称", title: "ETFの名前と、グループ", cls: "stock-cell", render: (e) => (
    <>
      <span className="name-text" title={e.name_en ? `${e.name}\n${e.name_en}` : e.name}>{e.name}</span>
      <span className="sub sector-line">{e.group}</span>
    </>
  ) },
  { key: "price", label: "株価", title: "ドル建ての株価(終値)", numeric: true, render: (e) => usd(e.metrics.price) },
  { key: "yield", label: "利回り", numeric: true,
    title: "直近12か月の分配金の合計 ÷ 株価(税引前)。下段の「目安」は、過去10年の月末利回りの上位25%ライン。現在の利回りが目安以上なら、緑で表示します",
    rowCls: (e) => (etfInZone(e) ? "in-zone" : ""),
    render: (e) => (<><b>{fmt(e.metrics.yield, 2, "%")}</b><div className="sub">目安 {fmt(e.metrics.buy_yield, 2, "%")}</div></>) },
  { key: "expense", label: "経費率", title: "保有にかかる年間の費用(信託報酬など)。低いほど有利", numeric: true, render: (e) => fmt(e.metrics.expense_ratio, 2, "%") },
  { key: "cagr", label: "分配の成長", numeric: true,
    title: "分配金(暦年の合計)の年平均成長率。5年分がなければ3年。下段は、何年分か",
    render: (e) => {
      const five = e.metrics.div_cagr_5y, v = five ?? e.metrics.div_cagr_3y;
      return v == null ? "-" : (<>{signed(v)}<div className="sub">年率・{five != null ? "5年" : "3年"}</div></>);
    } },
  { key: "inc", label: "連続増配", title: "分配金(暦年の合計)が、前の年より増え続けている年数(終わっていない今年は数えない)", numeric: true, render: (e) => `${e.metrics.increase_years}年` },
  { key: "nocut", label: "非減配", title: "分配金(暦年の合計)が、前の年より減っていない年数", numeric: true, render: (e) => `${e.metrics.nocut_years}年` },
  { key: "ret1", label: "リターン1年", title: "分配金を再投資したとして計算した、1年の騰落率(トータルリターン)。過去の実績で、将来を保証しません", numeric: true,
    rowCls: (e) => ((e.metrics.ret_1y ?? 0) < 0 ? "neg" : ""), render: (e) => signed(e.metrics.ret_1y) },
  { key: "ret3", label: "リターン3年", title: "分配金を再投資したとして計算した、3年間の年率リターン", numeric: true,
    rowCls: (e) => ((e.metrics.ret_3y ?? 0) < 0 ? "neg" : ""), render: (e) => signed(e.metrics.ret_3y) },
  { key: "aum", label: "純資産", title: "ETFの運用資産の総額(ドル)。大きいほど、売買しやすく、なくなりにくい", numeric: true, render: (e) => bigUsd(e.metrics.aum) },
];

interface Props {
  rows: Etf[];
  sortKey: EtfSortKey;
  sortDir: EtfSortDir;
  onSort: (k: EtfSortKey) => void;
  onOpen: (symbol: string) => void;
}

export default function EtfTable({ rows, sortKey, sortDir, onSort, onOpen }: Props) {
  return (
    <div className="table-wrap">
      <table className="etf">
        <thead>
          <tr>
            {COLS.map((c) => (
              <th key={c.key} className={`${c.numeric ? "n " : ""}${c.cls ?? ""}`} title={c.title} onClick={() => onSort(c.key)}>
                {c.label}{sortKey === c.key ? (sortDir === 1 ? " ▲" : " ▼") : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((e) => (
            <tr key={e.symbol} onClick={() => onOpen(e.symbol)}>
              {COLS.map((c) => <td key={c.key} className={`${c.numeric ? "n " : ""}${c.cls ?? ""} ${c.rowCls?.(e) ?? ""}`}>{c.render(e)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && <p className="empty">該当するETFがありません</p>}
    </div>
  );
}
