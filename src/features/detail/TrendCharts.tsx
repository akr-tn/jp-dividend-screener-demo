import type { Trend } from "../../types";
import TrendChart, { type TrendSeries } from "../../components/charts/TrendChart";
import { compactYen, hasValues, pct1, perShare, times } from "../../lib/trends";

const BLUE = "var(--acc)", GREEN = "var(--good)", AMBER = "var(--warn)", GRAY = "#8b95a5";

interface Chart { title: string; note?: string; series: TrendSeries[]; fmt: (v: number) => string; labels?: boolean }

const CHARTS: Chart[] = [
  { title: "キャッシュフロー(円)", fmt: compactYen, labels: false,
    note: "営業CFは本業で稼いだ現金。投資CFは、マイナスなら設備や有価証券への投資。財務CFは、マイナスなら、借入の返済や配当・自社株買い。フリーCF=営業CF−設備投資。",
    series: [{ key: "op_cf", label: "営業CF", color: BLUE }, { key: "inv_cf", label: "投資CF", color: AMBER }, { key: "fin_cf", label: "財務CF", color: GRAY }, { key: "fcf", label: "フリーCF", color: GREEN, kind: "line" }] },
  { title: "売上高(円)", fmt: compactYen, series: [{ key: "revenue", label: "売上高", color: BLUE }] },
  { title: "営業利益・純利益(円)", fmt: compactYen, series: [{ key: "op_income", label: "営業利益", color: BLUE }, { key: "net_income", label: "純利益", color: GREEN }] },
  { title: "売上・利益の成長率(前の期比)", fmt: pct1, series: [{ key: "revenue_growth", label: "売上成長", color: BLUE }, { key: "profit_growth", label: "利益成長(純利益)", color: GREEN }] },
  { title: "ROE・ROA・営業利益率", fmt: pct1, note: "ROE=純利益÷期末の自己資本。ROA=純利益÷期末の総資産(借入を含む全体のお金で、どれだけ稼いだか)。営業利益率=営業利益÷売上高。", series: [{ key: "roe", label: "ROE", color: BLUE, kind: "line" }, { key: "roa", label: "ROA", color: AMBER, kind: "line" }, { key: "op_margin", label: "営業利益率", color: GREEN, kind: "line" }] },
  { title: "有利子負債と現金等(円)", fmt: compactYen, note: "有利子負債(借入金・社債。リース債務を含むことがあります)と、現金・短期投資(期末)。現金等が有利子負債以上なら、実質無借金です。", series: [{ key: "debt", label: "有利子負債", color: AMBER }, { key: "cash", label: "現金等", color: BLUE }] },
  { title: "自己資本比率", fmt: pct1, note: "自己資本÷総資産(期末)。業種で水準が大きく違います(銀行・リースなどは低い)。", series: [{ key: "equity_ratio", label: "自己資本比率", color: BLUE, kind: "line" }] },
  { title: "1株利益(EPS)と1株配当", fmt: perShare, series: [{ key: "eps", label: "EPS", color: BLUE }, { key: "dps", label: "1株配当", color: GREEN }] },
  { title: "配当性向", fmt: pct1, note: "1株配当÷EPS。100%を超えると、利益以上に配当を払っています。", series: [{ key: "payout", label: "配当性向", color: AMBER, kind: "line" }] },
  { title: "PER・PBR(決算期末の株価)", fmt: times, note: "決算期末の株価で見た倍率。PERは1株利益、PBRは1株純資産に対する株価。", series: [{ key: "per", label: "PER", color: BLUE, kind: "line" }, { key: "pbr", label: "PBR", color: GREEN, kind: "line" }] },
];

/** 詳細の「財務の推移」。決算期ごとの値のグラフを並べる(Yahooで取れる、直近4〜5期)。取れない項目(値が1つもない)のグラフは、出さない */
export default function TrendCharts({ rows }: { rows: Trend[] }) {
  const charts = CHARTS.filter((c) => c.series.some((s) => hasValues(rows, s.key)));
  if (rows.length < 2 || !charts.length) return null;
  const lacksCf = !hasValues(rows, "inv_cf") && !hasValues(rows, "fin_cf");
  return (
    <section className="trends">
      <h3 className="tr-h">財務の推移(決算期ごと・直近{rows.length}期)</h3>
      <p className="sub tr-note">Yahoo Financeで取れる、直近4〜5期だけです。値が取れない期は、飛ばします。採点には、使っていません。{lacksCf && "投資CF・財務CFは、次のデータの全取得から出ます。"}</p>
      <div className="two">
        {charts.map((c) => (
          <div className="card" key={c.title}>
            <h3>{c.title}</h3>
            <TrendChart rows={rows} series={c.series} fmt={c.fmt} labels={c.labels} />
            {c.note && <p className="sub yl-note">{c.note}</p>}
          </div>
        ))}
      </div>
    </section>
  );
}
