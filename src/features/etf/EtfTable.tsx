import { useRef, type ReactNode } from "react";
import type { Etf } from "../../types";
import { fmt } from "../../lib/format";
import { useDragScroll } from "../../hooks/useDragScroll";
import { useStickyHeader } from "../../hooks/useStickyHeader";
import { etfBuy, etfInZone, etfYield, noDividends, type EtfSortDir, type EtfSortKey, type Money } from "../../lib/etf";

/** 円のときは、円建てのリターン(為替を含む)。為替が取れていなければ、ドル建て */
const ret = (e: Etf, m: Money, k: "ret_1y" | "ret_3y"): number | null => (m.ccy === "jpy" && e.jpy ? e.jpy[k] : e.metrics[k]);

const signed = (v: number | null | undefined, d = 1): string => (v == null ? "-" : (v > 0 ? "+" : "") + v.toFixed(d) + "%");

interface Col {
  key: EtfSortKey;
  label: ReactNode;
  title?: string;
  numeric?: boolean;
  /** 見出しと、すべての行に付けるクラス */
  cls?: string;
  /** 行ごとに変わるクラス(緑・赤など) */
  rowCls?: (e: Etf, m: Money) => string;
  render: (e: Etf, m: Money) => ReactNode;
  /** 円のときの、見出しの説明(なければ title) */
  titleJpy?: string;
}

const COLS: Col[] = [
  { key: "symbol", label: "コード", title: "ティッカー(米国の銘柄コード)", cls: "code-cell", render: (e) => e.symbol },
  { key: "name", label: "名称", title: "ETFの名前と、グループ", cls: "stock-cell", render: (e) => (
    <>
      <div className="name-line">
        <span className="name-text" title={e.name_en ? `${e.name}\n${e.name_en}` : e.name}>{e.name}</span>
        {etfBuy(e) === "buy" && <span className="q-badge" title="利回りが、過去10年の月末利回りの上位20%ライン(目安)以上で、直近の通年の分配も減っていません。決算がないので、日本株の買い時のような総合判定ではなく、利回りの位置だけの簡易判定です">買い時</span>}
        {etfBuy(e) === "check" && <span className="c-badge c-check" title="利回りは目安以上ですが、直近の通年の分配が減っています。利回りが、株価の下落や、分配の不安定さで高く出ている可能性があるので、買い時とはせず、要確認にしています">要確認</span>}
      </div>
      <span className="sub sector-line">{e.group}</span>
    </>
  ) },
  { key: "price", label: "株価", title: "ドル建ての株価(終値)", titleJpy: "円に換算した株価(終値 × 最新の円/ドル)", numeric: true, render: (e, m) => m.price(e.metrics.price) },
  { key: "yield", label: "利回り", numeric: true,
    title: "直近12か月の分配金の合計 ÷ 株価(税引前)。下段の「目安」は、過去10年の月末利回り(ドル建て)の上位20%ライン。ドル建ての利回りが目安以上なら、緑で表示します",
    titleJpy: "円建ての利回り = 円に換算した直近12か月の分配金(受け取った日の為替) ÷ 円に換算した今の株価(最新の為替)。円安が進んだ分だけ、ドル建てより低く出ます。下段の「目安」は、過去10年の月末利回り(ドル建て)の上位20%ラインで、緑の表示も、ドル建ての利回りで決めます",
    rowCls: (e) => (etfInZone(e) ? "in-zone" : ""),
    render: (e, m) => (noDividends(e) ? <><b>-</b><div className="sub">分配金なし</div></> : <><b>{fmt(etfYield(e, m.ccy, m.rate), 2, "%")}</b><div className="sub">目安 {fmt(e.metrics.buy_yield, 2, "%")}{m.ccy === "jpy" && "(ドル)"}</div></>) },
  { key: "expense", label: "経費率", title: "保有にかかる年間の費用(信託報酬など)。低いほど有利", numeric: true, render: (e) => fmt(e.metrics.expense_ratio, 2, "%") },
  { key: "cagr", label: "分配の成長", numeric: true,
    title: "分配金(暦年の合計)の年平均成長率。5年分がなければ3年。下段は、何年分か",
    render: (e) => {
      const five = e.metrics.div_cagr_5y, v = five ?? e.metrics.div_cagr_3y;
      return v == null ? "-" : (<>{signed(v)}<div className="sub">年率・{five != null ? "5年" : "3年"}</div></>);
    } },
  { key: "inc", label: "連続増配", title: "分配金(暦年の合計)が、前の年より増え続けている年数(終わっていない今年は数えない)", numeric: true, render: (e) => (noDividends(e) ? "-" : `${e.metrics.increase_years}年`) },
  { key: "nocut", label: "非減配", title: "分配金(暦年の合計)が、前の年より減っていない年数", numeric: true, render: (e) => (noDividends(e) ? "-" : `${e.metrics.nocut_years}年`) },
  { key: "ret1", label: "リターン1年", title: "分配金を再投資したとして計算した、1年の騰落率(トータルリターン)。過去の実績で、将来を保証しません",
    titleJpy: "円で見た、分配金込みの1年の騰落率。ドルで買った時点と今の為替の差(為替差損益)を含みます。過去の実績で、将来を保証しません", numeric: true,
    rowCls: (e, m) => ((ret(e, m, "ret_1y") ?? 0) < 0 ? "neg" : ""), render: (e, m) => signed(ret(e, m, "ret_1y")) },
  { key: "ret3", label: "リターン3年", title: "分配金を再投資したとして計算した、3年間の年率リターン",
    titleJpy: "円で見た、分配金込みの3年間の年率リターン(為替差損益を含む)", numeric: true,
    rowCls: (e, m) => ((ret(e, m, "ret_3y") ?? 0) < 0 ? "neg" : ""), render: (e, m) => signed(ret(e, m, "ret_3y")) },
  { key: "aum", label: "純資産", title: "ETFの運用資産の総額(ドル)。大きいほど、売買しやすく、なくなりにくい", titleJpy: "ETFの運用資産の総額(最新の為替で円に換算)。大きいほど、売買しやすく、なくなりにくい", numeric: true, render: (e, m) => m.big(e.metrics.aum) },
];

/** 個別株のタブでは、経費率・純資産(ETFの項目)の代わりに、PER・配当性向・時価総額を出す */
const STOCK_COLS: Col[] = [
  { key: "per", label: "PER", title: "株価 ÷ 1株あたり利益(Yahooの値)。低いほど割安の目安", numeric: true, render: (e) => fmt(e.company?.per, 1, "倍") },
  { key: "payout", label: "配当性向", title: "利益のうち、配当に回している割合(Yahooの値)", numeric: true, render: (e) => fmt(e.company?.payout, 0, "%") },
  { key: "mcap", label: "時価総額", title: "時価総額(ドル)", titleJpy: "時価総額(最新の為替で円に換算)", numeric: true, render: (e, m) => m.big(e.company?.market_cap) },
];
const stockCols: Col[] = [
  ...COLS.filter((c) => c.key !== "expense" && c.key !== "aum").map((c) => (c.key === "name" ? { ...c, title: "会社名と、グループ" } : c)),
  ...STOCK_COLS,
];

interface Props {
  stock: boolean;
  rows: Etf[];
  sortKey: EtfSortKey;
  sortDir: EtfSortDir;
  onSort: (k: EtfSortKey) => void;
  money: Money;
  onOpen: (symbol: string) => void;
}

export default function EtfTable({ stock, rows, sortKey, sortDir, onSort, money, onOpen }: Props) {
  const wrap = useDragScroll<HTMLDivElement>();
  const head = useRef<HTMLDivElement>(null);
  useStickyHeader(wrap, head);
  const cols = stock ? stockCols : COLS;
  return (
    <>
    <div className="sticky-head" ref={head} />   {/* 横にスクロールする表の、固定する見出し(useStickyHeader が、中身を作る) */}
    <div className="table-wrap" ref={wrap}>
      <table className="etf">
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c.key} className={`${c.numeric ? "n " : ""}${c.cls ?? ""}`} title={money.ccy === "jpy" && c.titleJpy ? c.titleJpy : c.title} onClick={() => onSort(c.key)}>
                {c.label}{sortKey === c.key ? (sortDir === 1 ? " ▲" : " ▼") : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((e) => (
            <tr key={e.symbol} onClick={() => onOpen(e.symbol)}>
              {cols.map((c) => <td key={c.key} className={`${c.numeric ? "n " : ""}${c.cls ?? ""} ${c.rowCls?.(e, money) ?? ""}`}>{c.render(e, money)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && <p className="empty">該当する銘柄がありません</p>}
    </div>
    </>
  );
}
