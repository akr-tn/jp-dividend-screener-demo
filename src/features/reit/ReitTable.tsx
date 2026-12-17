import { useRef, type ReactNode } from "react";
import type { Etf } from "../../types";
import { bigJpy, fmt, jpy } from "../../lib/format";
import { useDragScroll } from "../../hooks/useDragScroll";
import { useStickyHeader } from "../../hooks/useStickyHeader";
import { etfBuy, etfInZone, noDividends, type EtfSortDir, type EtfSortKey } from "../../lib/etf";
import { LTV_WARN, PAYOUT_FFO_WARN, ltvHigh, payoutHigh, periodLabel } from "../../lib/reitFin";

const signed = (v: number | null | undefined, d = 1): string => (v == null ? "-" : (v > 0 ? "+" : "") + v.toFixed(d) + "%");

interface Col {
  key: EtfSortKey;
  label: ReactNode;
  title?: string;
  numeric?: boolean;
  cls?: string;
  rowCls?: (e: Etf) => string;
  render: (e: Etf) => ReactNode;
}

const BUY_TITLE = "利回りが、過去10年の月末利回りの上位20%ライン(目安)以上で、直近の通年の分配も減っていません。決算の中身(物件・借入)は見ていない、利回りの位置だけの目安です";
const CHECK_TITLE = "利回りは目安以上ですが、直近の通年の分配が減っています。利回りが、株価の下落や、分配の不安定さで高く出ている可能性があります";

const COLS: Col[] = [
  { key: "symbol", label: "コード", title: "東証の銘柄コード", cls: "code-cell", render: (e) => e.symbol },
  { key: "name", label: "名称", title: "投資法人の名前と、グループ(投資する不動産の種類)", cls: "stock-cell", render: (e) => (
    <>
      <div className="name-line">
        <span className="name-text" title={e.name_en ? `${e.name}\n${e.name_en}` : e.name}>{e.name}</span>
        {etfBuy(e) === "buy" && <span className="q-badge" title={BUY_TITLE}>買い時</span>}
        {etfBuy(e) === "check" && <span className="c-badge c-check" title={CHECK_TITLE}>要確認</span>}
      </div>
      <span className="sub sector-line">{e.group}</span>
    </>
  ) },
  { key: "price", label: "株価", title: "投資口価格(終値・円)", numeric: true, render: (e) => jpy(e.metrics.price) },
  { key: "yield", label: "利回り", numeric: true,
    title: "直近12か月の分配金の合計 ÷ 投資口価格(税引前)。下段の「目安」は、過去10年の月末利回りの上位20%ライン。現在の利回りが目安以上なら、緑で表示します(割安とは限りません)",
    rowCls: (e) => (etfInZone(e) ? "in-zone" : ""),
    render: (e) => (noDividends(e) ? <><b>-</b><div className="sub">分配金なし</div></> : <><b>{fmt(e.metrics.yield, 2, "%")}</b><div className="sub">目安 {fmt(e.metrics.buy_yield, 2, "%")}</div></>) },
  { key: "pbr", label: "PBR", title: "投資口価格 ÷ 1口あたり純資産(帳簿価額ベース)。低いほど割安。REITの「NAV倍率」(不動産の時価ベース)とは別で、含み益のある物件が多いと、1倍を超えていても割高とは限りません。ETFにはありません", numeric: true,
    render: (e) => (e.metrics.pbr == null ? "-" : e.metrics.pbr.toFixed(2)) },
  { key: "ltv", label: "LTV近似", numeric: true,
    title: `有利子負債 ÷ 総資産(Yahooの決算データ。簿価ベースの近似で、REITが公表するLTVとは別)。低いほど、借入への依存が小さい。${LTV_WARN}%以上は、色を変えます(仮の目安)。下段は、その決算期`,
    rowCls: (e) => (ltvHigh(e) ? "warn-num" : ""),
    render: (e) => (e.metrics.ltv == null ? "-" : <>{e.metrics.ltv.toFixed(1)}%<div className="sub">{periodLabel(e.metrics.fin_period)}</div></>) },
  { key: "payoutFfo", label: "分配÷FFO", numeric: true,
    title: `分配金の支払い ÷ FFOの近似(純利益 + 減価償却費)。低いほど、分配金に余力がある。${PAYOUT_FFO_WARN}%より高いと、色を変えます(仮の目安)。物件の売却益で分配金を増やしている場合は、実態とずれます`,
    rowCls: (e) => (payoutHigh(e) ? "warn-num" : ""),
    render: (e) => (e.metrics.payout_ffo == null ? "-" : `${e.metrics.payout_ffo.toFixed(0)}%`) },
  { key: "mcap", label: "時価総額", title: "投資口価格 × 発行口数。小さいと、売買しにくく、増資(公募)の影響も受けやすい。ETFは、純資産", numeric: true, render: (e) => bigJpy(e.metrics.market_cap) },
  { key: "cagr", label: "分配の成長", numeric: true, title: "分配金(暦年の合計)の年平均成長率。5年分がなければ3年。下段は、何年分か",
    render: (e) => {
      const five = e.metrics.div_cagr_5y, v = five ?? e.metrics.div_cagr_3y;
      return v == null ? "-" : (<>{signed(v)}<div className="sub">年率・{five != null ? "5年" : "3年"}</div></>);
    } },
  { key: "inc", label: "連続増配", title: "分配金(暦年の合計)が、前の年より増え続けている年数(終わっていない今年は数えない)", numeric: true, render: (e) => (noDividends(e) ? "-" : `${e.metrics.increase_years}年`) },
  { key: "nocut", label: "非減配", title: "分配金(暦年の合計)が、前の年より減っていない年数", numeric: true, render: (e) => (noDividends(e) ? "-" : `${e.metrics.nocut_years}年`) },
  { key: "ret1", label: "リターン1年", title: "分配金を再投資したとして計算した、1年の騰落率(トータルリターン)。過去の実績で、将来を保証しません", numeric: true,
    rowCls: (e) => ((e.metrics.ret_1y ?? 0) < 0 ? "neg" : ""), render: (e) => signed(e.metrics.ret_1y) },
  { key: "ret3", label: "リターン3年", title: "分配金を再投資したとして計算した、3年間の年率リターン", numeric: true,
    rowCls: (e) => ((e.metrics.ret_3y ?? 0) < 0 ? "neg" : ""), render: (e) => signed(e.metrics.ret_3y) },
];

interface Props {
  rows: Etf[];
  sortKey: EtfSortKey;
  sortDir: EtfSortDir;
  onSort: (k: EtfSortKey) => void;
  onOpen: (code: string) => void;
}

export default function ReitTable({ rows, sortKey, sortDir, onSort, onOpen }: Props) {
  const wrap = useDragScroll<HTMLDivElement>();
  const head = useRef<HTMLDivElement>(null);
  useStickyHeader(wrap, head);
  return (
    <>
    <div className="sticky-head" ref={head} />   {/* 横にスクロールする表の、固定する見出し(useStickyHeader が、中身を作る) */}
    <div className="table-wrap" ref={wrap}>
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
      {rows.length === 0 && <p className="empty">該当するREITがありません</p>}
    </div>
    </>
  );
}
