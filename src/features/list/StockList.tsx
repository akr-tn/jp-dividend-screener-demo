import { DIV_BASIS_LABEL } from "../../lib/dividend";
import { useMemo, useRef, useState } from "react";
import { sectorOptions } from "../../lib/sectors";
import { policyCounts } from "../../lib/policy";
import type { EtfDataset, QualityCriteria, ReitDataset, Stock } from "../../types";
import type { SavedHoldings } from "../../hooks/useMyHoldings";
import type { EtfPrefs } from "../../lib/etf";
import type { ListPrefs } from "../../lib/prefs";
import { defaultDir, defaultFilters, filterStocks, isLongTerm, sortStocks, type SortKey } from "../../lib/stocks";
import CriteriaNotes from "./CriteriaNotes";
import FilterBar from "./FilterBar";
import PresetBar from "./PresetBar";
import { presetOf, type PresetId } from "../../lib/presets";
import StockTable from "./StockTable";
import ChecklistTable from "./ChecklistTable";
import EtfList from "../etf/EtfList";
import ChartBoard from "./ChartBoard";
import { cutAlert, type CutAlert } from "../../lib/cutAlert";
import { isUsStock } from "../../lib/etf";
import ReitList from "../reit/ReitList";
import MyPortfolio from "../portfolio/MyPortfolio";
import NoticeList from "../notice/NoticeList";
import { countNew, type DisclosureData, type LiveCheck, type NoticeData } from "../../lib/notice";
import TestView from "../test/TestView";
import Glossary from "../glossary/Glossary";
import type { Layout } from "./columns";

interface Props {
  stocks: Stock[];
  /** 前回の更新からの変化(通知)。まだ作られていなければ null */
  changes: NoticeData | null;
  changesLoaded: boolean;
  live: LiveCheck | null;
  /** 配当の発表(適時開示)。まだなければ null */
  disclosures: DisclosureData | null;
  /** 優良銘柄の基準(「優良のみ」の説明用) */
  criteria: QualityCriteria;
  /** 最新の株価の日付(テーブルの注記用) */
  priceDate: string | null;
  /** 絞り込み・並び順・かんたん/くわしく。画面をまたいで残すため、状態は親(App)が持つ */
  prefs: ListPrefs;
  onPrefs: (p: ListPrefs) => void;
  favs: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  /** 保有している日本株のコード(「保有」の印と、「保有のみ」の絞り込み) */
  held: ReadonlySet<string>;
  /** 読み込んだ保有銘柄(ポートフォリオのタブに渡す。状態は、Appが持つ) */
  holdings: SavedHoldings | null;
  onHoldings: (h: SavedHoldings | null) => void;
  onOpen: (code: string) => void;
  /** 米国ETF(別のデータ。ETFのタブを開いたときに読み込む) */
  etfs: EtfDataset | null;
  etfError: string | null;
  etfPrefs: EtfPrefs;
  onEtfPrefs: (p: EtfPrefs) => void;
  /** 米国株の一覧の絞り込み・並び順 */
  usPrefs: EtfPrefs;
  onUsPrefs: (p: EtfPrefs) => void;
  onOpenEtf: (symbol: string) => void;
  /** J-REIT(別のデータ。J-REITのタブを開いたときに読み込む) */
  reits: ReitDataset | null;
  reitError: string | null;
  reitPrefs: EtfPrefs;
  onReitPrefs: (p: EtfPrefs) => void;
  onOpenReit: (code: string) => void;
}

export default function StockList({ stocks, changes, changesLoaded, live, disclosures, criteria, priceDate, prefs, onPrefs, favs, onToggleFav, held, holdings, onHoldings, onOpen, etfs, etfError, etfPrefs, onEtfPrefs, usPrefs, onUsPrefs, onOpenEtf, reits, reitError, reitPrefs, onReitPrefs, onOpenReit }: Props) {
  const { layout, board, boardUnit, filters, sortKey, sortDir, view, divBasis } = prefs;
  const watching = view === "watch";
  const usView = view === "ustock";
  const etfView = view === "etf" || usView;   // 米国ETFと米国株は、どちらも日本株とは別のデータ
  const lastUs = useRef<"etf" | "ustock">("etf");   // 別のタブから戻ったとき、前に見ていた方を開く
  if (etfView) lastUs.current = usView ? "ustock" : "etf";
  const usCount = etfs ? etfs.etfs.filter(isUsStock).length : 0;
  const reitView = view === "reit";
  const guideView = view === "glossary";
  const pfView = view === "portfolio";
  const noticeView = view === "notice";
  const testing = view === "test";

  const rows = useMemo(
    () => sortStocks(filterStocks(watching ? stocks.filter((s) => s.watch) : stocks, filters, favs, held, new Date(), divBasis), sortKey, sortDir, favs, divBasis),
    [stocks, watching, filters, favs, held, sortKey, sortDir, divBasis],
  );
  const alerts = useMemo(() => {
    const out = new Map<string, CutAlert>();
    for (const s of stocks) {
      const a = s.watch ? cutAlert(s, disclosures?.items) : null;
      if (a) out.set(s.code, a);
    }
    return out;
  }, [stocks, disclosures]);
  const [onlyCut, setOnlyCut] = useState(false);
  // 印の絞り込みは、ウォッチのタブだけ。ほかの絞り込みと重ねる
  const watchRows = onlyCut && alerts.size > 0 ? rows.filter((s) => alerts.has(s.code)) : rows;
  const redCount = [...alerts.values()].filter((a) => a.level === "red").length;
  const qualityCount = useMemo(() => stocks.filter((s) => s.quality).length, [stocks]);
  const longTermCount = useMemo(() => stocks.filter(isLongTerm).length, [stocks]);
  const lowRiskCount = useMemo(() => stocks.filter((s) => s.cut_risk?.level === "低").length, [stocks]);
  const highRiskCount = useMemo(() => stocks.filter((s) => s.cut_risk?.level === "高").length, [stocks]);
  const sectors = useMemo(() => sectorOptions(stocks), [stocks]);
  const policyCnt = useMemo(() => policyCounts(stocks), [stocks]);
  const debtCnt = useMemo(() => {
    const free = stocks.filter((s) => s.metrics.debt_status === "無借金").length;
    return { free, net: free + stocks.filter((s) => s.metrics.debt_status === "実質無借金").length };
  }, [stocks]);
  const watchCount = useMemo(() => stocks.filter((s) => s.watch).length, [stocks]);
  const mine = useMemo(() => new Set([...stocks.filter((s) => s.watch).map((s) => s.code), ...held, ...favs]), [stocks, held, favs]);   // ピックアップの「自分の銘柄」
  const watchCodes = useMemo(() => new Set(stocks.filter((s) => s.watch).map((s) => s.code)), [stocks]);
  const newCount = useMemo(() => countNew(changes, new Set([...watchCodes, ...held])), [changes, watchCodes, held]);   // タブの数字は、ウォッチと保有
  const total = watching ? watchCount : stocks.length;
  const presetBase = useMemo(() => (watching ? stocks.filter((s) => s.watch) : stocks), [stocks, watching]);
  // プリセットを押すと、いまの絞り込みを置き換えて、並び順も、そのプリセットに合わせる
  const pickPreset = (id: PresetId) => onPrefs({ ...prefs, filters: { ...defaultFilters, preset: id }, sortKey: presetOf(id).sort, sortDir: defaultDir(presetOf(id).sort) });

  const onSort = (k: SortKey) => {
    if (k === sortKey) onPrefs({ ...prefs, sortDir: sortDir === 1 ? -1 : 1 });
    else onPrefs({ ...prefs, sortKey: k, sortDir: defaultDir(k) });
  };
  const switchLayout = (l: Layout) => onPrefs({ ...prefs, layout: l, board: false });

  return (
    <section>
      <div className="tabs list-head">
        <div className="tab-buttons">
          <button className={!watching && !etfView && !reitView && !guideView && !pfView && !noticeView && !testing ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "all" })}>すべて</button>
          <button className={watching ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "watch" })}
            title="tickers.json に載せている、いつも取得する銘柄。分析用のチェックリストで見る">ウォッチ{watchCount > 0 ? `(${watchCount})` : ""}</button>
          <button className={reitView ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "reit" })}
            title="東証に上場する不動産投資信託(J-REIT)と、東証REIT指数連動ETF(日本株とは別のデータ)">Jリート{reits && reits.reits.length > 0 ? `(${reits.reits.length})` : ""}</button>
          <button className={pfView ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "portfolio" })}
            title="SBI証券の保有証券のCSVを読み込んで、自分の保有銘柄の利回り・年間配当・比率を見る(CSVは、このブラウザの中だけで処理します)">ポートフォリオ</button>
          <button className={etfView ? "on" : ""} onClick={() => { if (!etfView) onPrefs({ ...prefs, view: lastUs.current }); }}
            title="米国の主要な配当ETFと、定番の高配当・増配の個別株(日本株とは別のデータ)">米国株・ETF{etfs && etfs.etfs.length > 0 ? `(${etfs.etfs.length})` : ""}</button>
          <button className={noticeView ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "notice" })}
            title="前回の更新からの変化(候補への到達・判定の変化・新しい警告・目安利回りへの到達)。ウォッチ・保有・お気に入りの銘柄を中心に見る">通知{newCount > 0 ? `(${newCount})` : ""}</button>
          <button className={testing ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "test" })}
            title="長く持てて、いま安い銘柄を選んで見る(判定は、このタブだけのもの。ほかのタブとは違うことがあります)">ピックアップ</button>
          <button className={guideView ? "on" : ""} onClick={() => onPrefs({ ...prefs, view: "glossary" })}
            title="一覧や詳細に出てくる指標・判定・警告の意味と、見方の目安">指標の説明</button>
        </div>
        {etfView && <div className="layout-toggle" role="group" aria-label="米国の個別株とETFの切り替え">
          <button className={!usView ? "on" : ""} aria-pressed={!usView} onClick={() => onPrefs({ ...prefs, view: "etf" })}>ETF{etfs && etfs.etfs.length > 0 ? `(${etfs.etfs.length - usCount})` : ""}</button>
          <button className={usView ? "on" : ""} aria-pressed={usView} onClick={() => onPrefs({ ...prefs, view: "ustock" })}>個別株{usCount > 0 ? `(${usCount})` : ""}</button>
        </div>}
        {!etfView && !reitView && !guideView && !pfView && !noticeView && !testing && <span className="list-count">{rows.length === total ? `${total}銘柄` : `${rows.length} / ${total}銘柄`}</span>}
        {!etfView && !reitView && !guideView && !noticeView && !testing && <div className="layout-toggle basis-toggle" role="group" aria-label="配当の基準の切り替え">
          {(["actual", "forecast"] as const).map((b) => (
            <button key={b} className={divBasis === b ? "on" : ""} aria-pressed={divBasis === b} onClick={() => onPrefs({ ...prefs, divBasis: b })}
              title={b === "actual" ? "直近12か月に払われた配当(実績)で、利回り・年間配当を見る" : "会社の予想の年間配当(Yahoo)で、利回り・年間配当を見る(予想が取れない銘柄は、利回りが「-」。年間配当の見込みは、実績で代わりにします)"}>配当:{DIV_BASIS_LABEL[b]}</button>
          ))}
        </div>}
        {!etfView && !reitView && !guideView && !pfView && !noticeView && !testing && <div className="layout-toggle" role="group" aria-label="表示の切り替え">
          {watching ? <button className={!board ? "on" : ""} aria-pressed={!board} onClick={() => onPrefs({ ...prefs, board: false })} title="条件チェックの一覧">一覧</button> : <>
          <button className={!board && layout === "simple" ? "on" : ""} aria-pressed={!board && layout === "simple"} onClick={() => switchLayout("simple")}
            title="コード・銘柄・株価・利回り・判定・チェック・総合点(参考)を、ひと目で(スマホでも、横にスクロールしません。スマホ縦では、判定まで)">かんたん</button>
          <button className={!board && layout === "full" ? "on" : ""} aria-pressed={!board && layout === "full"} onClick={() => switchLayout("full")}
            title="すべての指標を並べて見る(横にスクロールしても、銘柄は左に固定)">くわしく</button>
          </>}
          <button className={board ? "on" : ""} aria-pressed={board} onClick={() => onPrefs({ ...prefs, board: true })}
            title="1銘柄ずつ、株価のグラフ(日足・週足・月足)で見る">チャート</button>
        </div>}
      </div>
      {testing ? <TestView stocks={stocks} priceDate={priceDate} disclosures={disclosures} mine={mine} onOpen={onOpen} /> : guideView ? <Glossary criteria={criteria} /> : noticeView ? <NoticeList changes={changes} loaded={changesLoaded} live={live} disclosures={disclosures} stocks={stocks} watch={watchCodes} held={held} onOpen={onOpen} /> : pfView ? <MyPortfolio basis={divBasis} saved={holdings} onSaved={onHoldings} stocks={stocks} etfs={etfs} etfError={etfError} reits={reits} onOpen={onOpen} onOpenEtf={onOpenEtf} onOpenReit={onOpenReit} /> : etfView ? <EtfList key={view} stock={usView} etfs={etfs} error={etfError} prefs={usView ? usPrefs : etfPrefs} onPrefs={usView ? onUsPrefs : onEtfPrefs} onOpen={onOpenEtf} /> : reitView ? <ReitList reits={reits} error={reitError} prefs={reitPrefs} onPrefs={onReitPrefs} onOpen={onOpenReit} /> : <>
      {watching && alerts.size > 0 && <div className={"cut-banner" + (redCount > 0 ? " red" : "")} role="alert">
          <span><b>⚠ 減配・無配の銘柄が {alerts.size}件</b>あります{redCount > 0 ? `(赤: これから減る・出ていない ${redCount}件)` : ""}{alerts.size - redCount > 0 ? `(黄: 直近の確定した期で減配 ${alerts.size - redCount}件)` : ""}</span>
          <button type="button" aria-pressed={onlyCut} onClick={() => setOnlyCut(!onlyCut)}>{onlyCut ? "すべて表示" : "この銘柄だけ表示"}</button>
        </div>}
      <PresetBar stocks={presetBase} active={filters.preset} onPick={pickPreset} onClear={() => onPrefs({ ...prefs, filters: { ...filters, preset: "" } })} />
      <FilterBar filters={filters} onChange={(f) => onPrefs({ ...prefs, filters: f })} qualityCount={qualityCount} longTermCount={longTermCount} lowRiskCount={lowRiskCount} highRiskCount={highRiskCount} heldCount={held.size} criteria={criteria} sectors={sectors} policyCounts={policyCnt} debtCounts={debtCnt} />
      {/* 基準の説明は、いつも同じ場所に置く(「優良のみ」を押しても、表の位置がずれないように)。ウォッチも「すべて」と同じ */}
      <CriteriaNotes criteria={criteria} stocks={stocks} />
      {board ? <ChartBoard key={view} rows={watching ? watchRows : rows} unit={boardUnit} onUnit={(u) => onPrefs({ ...prefs, boardUnit: u })} theme={prefs.boardTheme} onTheme={(t) => onPrefs({ ...prefs, boardTheme: t })} alerts={alerts} onOpen={onOpen} />
      : watching ? <>
        <p className="sub scroll-hint">← 横にスクロールすると、続きの項目が見えます。銘柄を押すと、詳細を開きます。</p>
        <ChecklistTable rows={watchRows} alerts={alerts} divBasis={divBasis} onOpen={onOpen} sort={prefs.watchSort} onSort={(s) => onPrefs({ ...prefs, watchSort: s })} favs={favs} onToggleFav={onToggleFav} held={held} />
      </> : <>
        {layout === "full" && <p className="sub scroll-hint always">← 横にドラッグ(スマホ・タブレットは、スワイプ)すると、続きの列が見えます(銘柄は左に固定)</p>}
        <StockTable rows={rows} layout={layout} priceDate={priceDate} favs={favs} held={held} alerts={alerts} divBasis={divBasis} onSort={onSort} onToggleFav={onToggleFav} onOpen={onOpen} />
      </>}
      </>}
    </section>
  );
}
