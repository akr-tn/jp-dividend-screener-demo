import type { ReactNode } from "react";
import type { MoreData, MoreKey } from "../../types";
import { fmt, price, ymd, yen } from "../../lib/format";

type Row = [MoreKey, string, (v: number) => string, string?];     // [キー, 名前, 表示, 補足(ツールチップ)]

const num = (n: number) => Math.round(n).toLocaleString("ja-JP");
const pct = (v: number) => fmt(v, 1, "%");
const ratio = (v: number) => fmt(v, 2, "倍");

/** 画面に出す項目(グループごと)。取れなかった項目は、出さない */
const GROUPS: { title: string; rows: Row[] }[] = [
  { title: "収益性(最新の決算期)", rows: [
    ["gross_profit", "売上総利益", yen], ["gross_margin", "粗利率", pct], ["ebit", "EBIT(利払い・税引き前の利益)", yen],
    ["ebitda", "EBITDA", yen], ["ebitda_margin", "EBITDAマージン", pct], ["profit_margin", "純利益率", pct],
    ["depreciation", "減価償却費", yen], ["tax_rate", "税率", pct], ["rnd", "研究開発費", yen],
  ] },
  { title: "財務の余力", rows: [
    ["interest_coverage", "インタレストカバレッジ(EBIT÷支払利息)", ratio, "利払いの何倍、稼いでいるか。高いほど、借金の利払いに余裕がある"],
    ["interest_expense", "支払利息", yen], ["quick_ratio", "当座比率", ratio, "(現金・預金・売掛金など)÷流動負債。1倍以上が目安"],
    ["total_cash", "現金等(Yahoo)", yen], ["total_debt", "有利子負債(Yahoo)", yen, "リース債務を含むことがある"],
    ["working_capital", "運転資本", yen], ["inventory", "在庫", yen], ["receivables", "売掛金", yen],
    ["goodwill", "のれん", yen], ["minority", "少数株主持分", yen], ["book_value", "1株あたり純資産", price],
  ] },
  { title: "株価・売買の動き", rows: [
    ["ma50", "50日移動平均", price], ["ma200", "200日移動平均", price],
    ["avg_volume", "平均売買高(3か月)", (v) => `${num(v)}株`], ["avg_volume_10d", "平均売買高(10日)", (v) => `${num(v)}株`],
    ["insiders_pct", "内部者(役員など)の保有比率", pct],
  ] },
  { title: "配当・成長(Yahoo)", rows: [
    ["last_dividend", "直近の1回の配当", price], ["ttm_dividend_yahoo", "直近12か月の配当(Yahoo)", price],
    ["eq_growth", "四半期の利益成長率(前年同期比)", pct],
  ] },
];

/** 詳細の「ほかの指標」。Yahooの値のうち、これまで画面・採点に使っていなかったもの。判定には使わない。 */
export default function MoreCard({ more }: { more: MoreData }) {
  const groups = GROUPS.map((g) => ({ ...g, rows: g.rows.filter(([k]) => more.v[k] != null) })).filter((g) => g.rows.length > 0);
  if (groups.length === 0) return null;
  return (
    <div className="card more">
      <h3>ほかの指標(Yahoo。判定には使っていません)</h3>
      {groups.map((g) => (
        <section key={g.title}>
          <h4>{g.title}</h4>
          <div className="grid">
            {g.rows.map(([k, label, show, note]): ReactNode => (
              <div key={k} className="kpi" title={note}><div className="l">{label}</div><div className="v">{show(more.v[k]!)}</div></div>
            ))}
          </div>
        </section>
      ))}
      <p className="biz-note">
        Yahoo Financeの値です。決算表の項目は、{more.fy ? `${ymd(more.fy)} 期` : "最新の決算期"}の値です(取れなかった項目は、出しません)。
        金融業など、業種によって意味が変わる項目があります。ここの項目は、買い時の判定・チェックには、使っていません。
      </p>
    </div>
  );
}
