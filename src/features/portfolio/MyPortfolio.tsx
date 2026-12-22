import { useMemo, useRef, useState, type DragEvent, type ReactNode } from "react";
import type { EtfDataset, ReitDataset, Stock } from "../../types";
import { buildPositions, NO_YIELD_LABEL, defaultHoldDir, defaultHoldSort, filterPositions, HOLD_SORT_KEYS, JP_TAX, sortPositions, type HoldSort, type HoldSortKey, type AssetView, type MarketDividend, removeHolding, summarize, US_TAX_EFFECTIVE, type Position } from "../../lib/holdings";
import { decodeCsv, parseHoldingsCsv, type RawHolding } from "../../lib/holdingsCsv";
import { fmt, jpy } from "../../lib/format";
import type { SavedHoldings } from "../../hooks/useMyHoldings";
import Bars from "./Bars";
import YieldPie from "./YieldPie";
import { CalendarCard, ConcentrationCard, TargetCard } from "./PortfolioChecks";
import { DIV_BASIS_LABEL, type DivBasis } from "../../lib/dividend";
import { useStickyHeader } from "../../hooks/useStickyHeader";

interface Props {
  /** 読み込んだ保有銘柄と、その更新(状態は、App が持つ。一覧の「保有」の印と共有するため) */
  saved: SavedHoldings | null;
  onSaved: (h: SavedHoldings | null) => void;
  stocks: Stock[];
  etfs: EtfDataset | null;
  etfError: string | null;
  /** J-REIT(保有のJ-REITの、配当・グループを出すため) */
  reits: ReitDataset | null;
  onOpen: (code: string) => void;
  onOpenEtf: (symbol: string) => void;
  onOpenReit: (code: string) => void;
  /** 配当の基準(実績/予想)。日本株の年間配当に使う(切り替えは、一覧の上のボタン) */
  basis: DivBasis;
}

/** 保有の一覧の並べ替えを、ブラウザに覚えておく(詳細を開いて戻っても、そのまま) */
const HOLD_SORT_STORE = "hold-sort-v1";
function loadHoldSort(): HoldSort {
  try {
    const r = JSON.parse(localStorage.getItem(HOLD_SORT_STORE) ?? "null") as Partial<HoldSort> | null;
    if (r && (HOLD_SORT_KEYS as readonly unknown[]).includes(r.key) && (r.dir === 1 || r.dir === -1)) return { key: r.key as HoldSortKey, dir: r.dir };
  } catch { /* 読めなければ、初めの並び */ }
  return defaultHoldSort;
}

function Kpi({ label, children, sub }: { label: string; children: ReactNode; sub?: string }) {
  return <div className="kpi"><div className="l">{label}</div><div className="v">{children}</div>{sub && <div className="sub">{sub}</div>}</div>;
}

const signed = (v: number | null, f: (x: number) => string) => (v == null ? "-" : (v > 0 ? "+" : "") + f(v));

function Row({ p, total, onOpen, onOpenEtf, onOpenReit, onRemove }: { p: Position; total: number; onOpen: (c: string) => void; onOpenEtf: (s: string) => void; onOpenReit: (c: string) => void; onRemove: (p: Position) => void }) {
  const open = p.stock ? () => onOpen(p.stock!.code) : p.etf ? () => onOpenEtf(p.etf!.symbol) : p.reit ? () => onOpenReit(p.reit!.symbol) : null;
  return (
    <tr>
      <td className="hold-name">
        {/* 削除ボタンは、スマホで、横にスクロールしなくても見えるように、銘柄の欄(いちばん左)に置く */}
        <button className="hold-x" onClick={() => onRemove(p)} aria-label={`${p.name}を、一覧から削除`} title="この銘柄を、一覧から削除">×</button>
        {open ? <button className="pf-name" onClick={open} title="詳細を開く">{p.name}</button> : <span className="pf-name plain">{p.name}</span>}
        <div className="sub">{p.code ? `${p.code} ・ ` : ""}{p.group}{p.accounts > 1 ? ` ・ ${p.accounts}口座` : ""}</div>
        {p.note && <div className="sub hold-note">{p.note}</div>}
      </td>
      <td className="num">{p.value != null ? jpy(p.value) : "-"}<div className="sub">{p.qty.toLocaleString("ja-JP")}{p.kind === "fund" ? "口" : "株"}</div></td>
      <td className="num">{p.value && total > 0 ? `${((p.value / total) * 100).toFixed(1)}%` : "-"}</td>
      <td className="num"><b>{fmt(p.yieldNow, 2, "%")}</b></td>
      <td className="num">{fmt(p.yieldCost, 2, "%")}</td>
      <td className="num">{p.dividend != null ? jpy(p.dividend) : "-"}</td>
      <td>{p.tier ? <span className={`badge t-${p.tier}`}>{p.tier}</span> : "-"}</td>
    </tr>
  );
}

/** 配当の内訳の1枚(日本株、または米国)。評価額・配当・税引後・利回りを、縦に並べる */
function DividendCard({ title, m, tax, note }: { title: string; m: MarketDividend; tax: string; note: string }) {
  return (
    <div className="card hold-div">
      <h3>{title}</h3>
      {m.count === 0 ? <p className="sub">{note}</p> : (
        <dl>
          <div><dt>年間配当(税引前)</dt><dd><b>{jpy(m.dividend)}</b></dd></div>
          <div><dt>年間配当(税引後の目安)</dt><dd>{jpy(m.dividendAfterTax)}<span className="sub"> 税 {tax}</span></dd></div>
          <div><dt>現在の利回り</dt><dd>{fmt(m.yieldNow, 2, "%")}</dd></div>
          <div><dt>取得利回り</dt><dd>{fmt(m.yieldCost, 2, "%")}</dd></div>
          <div><dt>対象の評価額</dt><dd>{jpy(m.value)}<span className="sub"> {m.count}銘柄</span></dd></div>
        </dl>
      )}
    </div>
  );
}

/** 自分の保有銘柄(SBI証券・楽天証券の保有証券のCSV)を、ブラウザの中だけで読み、利回り・比率を見せる。複数のファイル(例: SBIと楽天)を、一度に選んで、まとめて読める */
/** 保有の一覧の表。見出しの行は、下にスクロールしても、画面の上に固定する(すべて・ウォッチの表と同じ。useStickyHeader) */
function HoldTable({ positions, total, arrow, onSort, onOpen, onOpenEtf, onOpenReit, onRemove }: {
  positions: Position[]; total: number; arrow: (key: HoldSortKey) => string; onSort: (key: HoldSortKey) => void;
  onOpen: (c: string) => void; onOpenEtf: (s: string) => void; onOpenReit: (c: string) => void; onRemove: (p: Position) => void;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const head = useRef<HTMLDivElement>(null);
  useStickyHeader(wrap, head);
  return (
    <>
      <div className="sticky-head" ref={head} />   {/* 横にスクロールする表の、固定する見出し(useStickyHeader が、中身を作る) */}
      <div className="hold-scroll" ref={wrap}>
        <table className="hold-table">
          <thead><tr>
            <th onClick={() => onSort("name")} title="押すと、銘柄名の五十音順に並びます(もう一度押すと、逆順)">銘柄{arrow("name")}</th>
            <th className="num" onClick={() => onSort("value")} title="押すと、評価額の大きい順に並びます(もう一度押すと、逆順)">評価額{arrow("value")}</th>
            <th className="num" onClick={() => onSort("value")} title="評価額の比率。評価額と同じ順に並びます">比率{arrow("value")}</th>
            <th className="num" onClick={() => onSort("yieldNow")} title="年間配当 ÷ 評価額。押すと、高い順に並びます(もう一度押すと、逆順)">現在利回り{arrow("yieldNow")}</th>
            <th className="num" onClick={() => onSort("yieldCost")} title="年間配当 ÷ 取得額。押すと、高い順に並びます(もう一度押すと、逆順)">取得利回り{arrow("yieldCost")}</th>
            <th className="num" onClick={() => onSort("dividend")} title="押すと、年間配当の大きい順に並びます(もう一度押すと、逆順)">年間配当(税引前){arrow("dividend")}</th>
            <th onClick={() => onSort("tier")} title="押すと、判定の良い順(厳選が先)に並びます(もう一度押すと、逆順)">判定{arrow("tier")}</th>
          </tr></thead>
          <tbody>{positions.map((p) => <Row key={p.key} p={p} total={total} onOpen={onOpen} onOpenEtf={onOpenEtf} onOpenReit={onOpenReit} onRemove={onRemove} />)}</tbody>
        </table>
      </div>
    </>
  );
}

export default function MyPortfolio({ saved, onSaved: setSaved, stocks, etfs, etfError, reits, onOpen, onOpenEtf, onOpenReit, basis }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const read = async (list: FileList | File[] | null | undefined) => {
    const files = Array.from(list ?? []);
    if (!files.length) return;
    setError(null); setSkipped([]);
    try {
      const holdings: RawHolding[] = [], skippedAll: string[] = [];
      for (const file of files) {
        const r = parseHoldingsCsv(decodeCsv(await file.arrayBuffer()));
        const label = files.length > 1 ? `「${file.name}」` : "このCSV";
        if (r.noHeader) { setError(`${label}からは、銘柄と数量の列が見つかりませんでした。SBI証券・楽天証券の、保有証券(保有商品)の一覧のCSVを選んでください。`); return; }
        if (!r.holdings.length) { setError(`${label}から、銘柄の行が読み取れませんでした(数量が0、または空です)。`); return; }
        holdings.push(...r.holdings); skippedAll.push(...r.skipped);
      }
      setSkipped(skippedAll);
      setSaved({ fileName: files.map((f) => f.name).join("、"), savedAt: new Date().toLocaleString("ja-JP"), holdings });
    } catch {
      setError("ファイルを読み込めませんでした。");
    }
    if (input.current) input.current.value = "";   // 同じファイルを、続けて選べるように
  };
  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); void read(e.dataTransfer.files); };

  const [view, setView] = useState<AssetView>("all");   // 日本株・米国株・投資信託の切り替え(読み込み直しても、そのまま)
  const all = useMemo(() => (saved ? buildPositions(saved.holdings, stocks, etfs, reits, basis) : []), [saved, stocks, etfs, reits, basis]);
  const counts = useMemo(() => ({ all: all.length, jp: filterPositions(all, "jp").length, us: filterPositions(all, "us").length, fund: filterPositions(all, "fund").length }), [all]);
  const shown: AssetView = view !== "all" && counts[view] === 0 ? "all" : view;   // 選んだ種類の銘柄を全部削除したら、すべてに戻す
  const filtered = useMemo(() => filterPositions(all, shown), [all, shown]);
  const sum = useMemo(() => summarize(filtered), [filtered]);
  const [sort, setSort] = useState<HoldSort>(loadHoldSort);
  const positions = useMemo(() => sortPositions(filtered, sort.key, sort.dir), [filtered, sort]);
  const onSort = (key: HoldSortKey) => {
    const next: HoldSort = sort.key === key ? { key, dir: sort.dir === 1 ? -1 : 1 } : { key, dir: defaultHoldDir(key) };
    setSort(next);
    try { localStorage.setItem(HOLD_SORT_STORE, JSON.stringify(next)); } catch { /* 保存できなくても、並べ替えは使える */ }
  };
  const arrow = (key: HoldSortKey) => (sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : "");
  const usPending = !!saved?.holdings.some((h) => h.section === "us") && !etfs && !etfError;

  /** 1つの銘柄を、保存した保有から取り除く(口座違いも、まとめて)。全部なくなれば、最初の画面に戻る。CSVを入れ直せば、元に戻る */
  const remove = (p: Position) => {
    if (!saved || !window.confirm(`「${p.name}」を、保有の一覧から削除します。よいですか。\n(同じCSVを入れ直すと、元に戻ります)`)) return;
    const rest = removeHolding(saved.holdings, p.key);
    setSaved(rest.length ? { ...saved, holdings: rest } : null);
  };

  const picker = (label: string, cls = "") => (
    <label className={`hold-btn ${cls}`}>
      {label}
      {/* accept は付けない: CSVの種類(MIME)は、Windowsや Android では「application/vnd.ms-excel」などになり、text/csv だけを許すと、選べなくなるため。中身は、読むときに確かめる */}
      <input ref={input} type="file" multiple hidden onChange={(e) => void read(e.target.files)} />
    </label>
  );

  if (!saved) {
    return (
      <div className="pf hold">
        <div className={"card hold-drop" + (drag ? " drag" : "")}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}>
          <h3>自分の保有銘柄を見る</h3>
          <p>SBI証券・楽天証券の、保有証券のCSVを選ぶと、評価額・利回り・年間配当・比率(円グラフ)を表示します。</p>
          <ol className="sub hold-steps">
            <li>SBI証券: ログイン →「口座管理」→「保有証券」→ 画面の下の「CSVダウンロード」</li>
            <li>楽天証券: ログイン →「資産残高・保有商品」→「保有商品一覧」→ 画面の下の「CSVで保存」</li>
            <li>保存したCSVを、ここに、ドラッグするか、下のボタンで選ぶ(両方の証券会社を使っているときは、2つのファイルを、一緒に選ぶと、まとめて見られます)</li>
          </ol>
          {picker("CSVファイルを選ぶ", "primary")}
          {error && <p className="hold-error" role="alert">{error}</p>}
          <p className="sub hold-privacy">🔒 CSVは、このブラウザの中だけで読みます。サーバーには送りません。次回から選び直さなくて済むよう、このブラウザにだけ保存します(あとで、画面から消せます)。</p>
        </div>
      </div>
    );
  }

  const unknown = positions.filter((p) => p.value == null).length;
  const usedActualCount = positions.filter((p) => p.usedActual).length;
  return (
    <div className="pf hold">
      <div className="hold-bar">
        <span className="sub">{saved.fileName || "保存した保有"}({saved.savedAt}に読み込み)・{all.length}銘柄</span>
        <span className="hold-actions">
          {picker("別のCSVに入れ替える")}
          <button className="hold-btn danger" onClick={() => { if (window.confirm("保存した保有銘柄を、このブラウザから消します。よいですか。")) { setSaved(null); setSkipped([]); setError(null); } }}>削除</button>
        </span>
      </div>
      {error && <p className="hold-error" role="alert">{error}</p>}
      {skipped.length > 0 && <p className="sub hold-error">数量が読み取れず、取り込めなかった行: {skipped.join("、")}</p>}
      {etfError && <p className="hold-error">{etfError}(米国株・ETFの評価額・配当は、計算できません)</p>}
      {usPending && <p className="sub">米国株・ETFのデータを読み込み中…</p>}

      <div className="ccy-switch pf-switch" role="group" aria-label="保有の種類">
        {([["all", "すべて"], ["jp", "日本株"], ["us", "米国株"], ["fund", "投資信託"]] as [AssetView, string][]).map(([k, label]) => (
          <button key={k} type="button" className={shown === k ? "on" : ""} aria-pressed={shown === k} disabled={k !== "all" && counts[k] === 0}
            title={k === "jp" ? "日本株とJリート" : k === "us" ? "米国ETFと米国株" : undefined} onClick={() => setView(k)}>
            {label}({counts[k]})
          </button>
        ))}
      </div>

      <div className="grid pf-kpis">
        <Kpi label="評価額の合計">{jpy(sum.value)}</Kpi>
        <Kpi label="評価損益" sub={signed(sum.pnlPct, (x) => `${x.toFixed(1)}%`)}>{signed(sum.pnl, (x) => jpy(Math.abs(x)).replace("¥", (x < 0 ? "-" : "") + "¥"))}</Kpi>
        <Kpi label="現在の利回り" sub={`評価額で見た、配当のある銘柄の利回り`}>{fmt(sum.yieldNow, 2, "%")}</Kpi>
        <Kpi label="取得利回り" sub="買ったときの金額で見た利回り">{fmt(sum.yieldCost, 2, "%")}</Kpi>
        <Kpi label={`年間配当(税引前・${DIV_BASIS_LABEL[basis]})`} sub={`日本株・Jリート ${jpy(sum.byMarket.jp.dividend)}・米国 ${jpy(sum.byMarket.us.dividend)}`}>{jpy(sum.dividend)}</Kpi>
        <Kpi label="年間配当(税引後の目安)" sub={`税 日本株 ${(JP_TAX * 100).toFixed(3)}%${positions.some((p) => p.kind === "etf" || p.kind === "ustock") ? `・米国株・ETF 約${(US_TAX_EFFECTIVE * 100).toFixed(1)}%` : ""}`}>{jpy(sum.dividendAfterTax)}</Kpi>
      </div>
      {sum.coverage < 0.999 && sum.value > 0 && (
        <p className="sub hold-cover">利回り・配当は、評価額の {(sum.coverage * 100).toFixed(0)}% にあたる銘柄(日本株・米国株・米国ETF)だけで計算しています。投資信託や、データにない銘柄は含みません。{unknown > 0 && `評価額を出せなかった銘柄が${unknown}件あり、合計に含めていません。`}</p>
      )}

      {shown !== "fund" && <>
        <h3 className="pf-h">配当の内訳{shown === "all" ? "(日本株・米国)" : ""}</h3>
        <div className="two">
          {shown !== "us" && <DividendCard title="日本株・Jリートの配当" m={sum.byMarket.jp} tax={`${(JP_TAX * 100).toFixed(3)}%`} note="配当を計算できる日本株が、ありません。" />}
          {shown !== "jp" && <DividendCard title="米国株・ETFの配当(円に直した額)" m={sum.byMarket.us} tax={`約${(US_TAX_EFFECTIVE * 100).toFixed(1)}%(米国10%+日本)`} note="配当を計算できる米国ETFが、ありません。" />}
        </div>
      </>}

      <h3 className="pf-h">配当カレンダー</h3>
      <CalendarCard positions={filtered} />

      <h3 className="pf-h">目標と集中リスク</h3>
      <div className="two">
        <TargetCard sum={sum} />
        <ConcentrationCard positions={filtered} />
      </div>

      <h3 className="pf-h">保有の一覧</h3>
      <HoldTable positions={positions} total={sum.value} arrow={arrow} onSort={onSort} onOpen={onOpen} onOpenEtf={onOpenEtf} onOpenReit={onOpenReit} onRemove={remove} />

      {sum.byYield.now.some((b) => b.weight > 0 && b.label !== NO_YIELD_LABEL) && <>
        <h3 className="pf-h">利回りの分布(評価額の比率)</h3>
        <div className="two">
          <YieldPie title="現在利回りの分布" bands={sum.byYield.now} note="銘柄ごとの、年間配当 ÷ 評価額 を、1%きざみの帯に分けて、その帯にある評価額の比率を出しています。銘柄名は、行に触れると出ます。" />
          <YieldPie title="取得利回りの分布" bands={sum.byYield.cost} note="銘柄ごとの、年間配当 ÷ 取得額 の帯です。取得額が分からない銘柄・配当のデータがない銘柄は「データなし」です(比率は、どちらも評価額)。" />
        </div>
      </>}

      <h3 className="pf-h">全体の構成(評価額の比率)</h3>
      <div className="two">
        {shown !== "fund" && <Bars title="資産の種類" rows={sum.byAsset} />}
        {(shown === "all" || shown === "jp") && <Bars title="銘柄の比率(日本株)" rows={sum.byPosition.jp} />}
        {(shown === "all" || shown === "us") && <Bars title="銘柄の比率(米国株・ETF)" rows={sum.byPosition.us} />}
        {(shown === "all" || shown === "fund") && <Bars title="銘柄の比率(投資信託)" rows={sum.byPosition.fund} />}
        {shown !== "fund" && <Bars title="業種・グループの比率" rows={sum.byGroup} />}
        {shown !== "fund" && shown !== "us" && <Bars title="規模の比率(日本株)" rows={sum.bySize} />}
        {shown !== "fund" && shown !== "us" && <Bars title="景気区分の比率(日本株)" rows={sum.byStyle} />}
        {shown !== "fund" && shown !== "us" && <Bars title="判定の比率(日本株)" rows={sum.byTier} />}
      </div>

      <ul className="sub pf-notes">
        <li>一覧の「×」で、銘柄を、一覧から削除できます(このブラウザの保存だけが変わります。CSVのファイルは、変わりません)。</li>
        <li>{basis === "actual"
          ? "配当は、直近12か月の実績です。"
          : `日本株の配当は、${basis === "fy" ? "前期の実績" : basis === "est" ? "今期の見込み(会社予想があればそれ。なければ推定)" : "会社の予想(Yahoo)"}×株数です。その値が取れない銘柄は、直近12か月の実績で代わりにしています${usedActualCount > 0 ? `(いま${usedActualCount}銘柄)` : ""}。米国ETF・Jリートは、この基準の値を持たないので、直近12か月の実績です。`}将来は保証されません。税引後は概算で、NISAは考えていません。</li>
        <li>米国株・ETFは、CSVの取得単価を、ドルと見なして、為替(最新)で円に直します。評価額も、アプリのデータの株価と為替で出します。</li>
        <li>機械的な集計で、投資の助言ではありません。投資は、自己責任でお願いします。</li>
      </ul>
    </div>
  );
}
