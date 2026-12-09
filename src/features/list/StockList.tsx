import { useMemo } from "react";
import type { QualityCriteria, Stock } from "../../types";
import type { ListPrefs } from "../../lib/prefs";
import { defaultDir, filterStocks, sortStocks, type SortKey } from "../../lib/stocks";
import FilterBar from "./FilterBar";
import StockTable from "./StockTable";
import { VIEW_SORT, type Layout, type View } from "./columns";

interface Props {
  stocks: Stock[];
  /** 優良銘柄の基準(タブの説明用) */
  criteria: QualityCriteria;
  /** 最新の株価の日付(テーブルの注記用) */
  priceDate: string | null;
  /** タブ・絞り込み・並び順。画面をまたいで残すため、状態は親(App)が持つ */
  prefs: ListPrefs;
  onPrefs: (p: ListPrefs) => void;
  favs: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  onOpen: (code: string) => void;
}

export default function StockList({ stocks, criteria, priceDate, prefs, onPrefs, favs, onToggleFav, onOpen }: Props) {
  const { view, layout, filters, sortKey, sortDir } = prefs;

  const effective = useMemo(() => ({ ...filters, onlyQuality: view === "quality" }), [filters, view]);
  const rows = useMemo(
    () => sortStocks(filterStocks(stocks, effective, favs), sortKey, sortDir, favs),
    [stocks, effective, favs, sortKey, sortDir],
  );
  const qualityCount = useMemo(() => stocks.filter((s) => s.quality).length, [stocks]);

  const onSort = (k: SortKey) => {
    if (k === sortKey) onPrefs({ ...prefs, sortDir: sortDir === 1 ? -1 : 1 });
    else onPrefs({ ...prefs, sortKey: k, sortDir: defaultDir(k) });
  };
  const switchLayout = (l: Layout) => onPrefs({ ...prefs, layout: l });
  const switchView = (v: View) => onPrefs({ ...prefs, view: v, sortKey: VIEW_SORT[v], sortDir: defaultDir(VIEW_SORT[v]) });

  return (
    <section>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={view === "all"} className={view === "all" ? "on" : ""} onClick={() => switchView("all")}>
          すべて<span className="cnt">{stocks.length}</span>
        </button>
        <button role="tab" aria-selected={view === "quality"} className={view === "quality" ? "on" : ""} onClick={() => switchView("quality")}>
          優良銘柄<span className="cnt">{qualityCount}</span>
        </button>
        <div className="layout-toggle" role="group" aria-label="表示の切り替え">
          <button className={layout === "simple" ? "on" : ""} aria-pressed={layout === "simple"} onClick={() => switchLayout("simple")}>かんたん</button>
          <button className={layout === "full" ? "on" : ""} aria-pressed={layout === "full"} onClick={() => switchLayout("full")}>くわしく</button>
          <button className={layout === "legacy" ? "on" : ""} aria-pressed={layout === "legacy"} onClick={() => switchLayout("legacy")}
            title="この変更の前の表(比較用)">従来</button>
        </div>
      </div>
      {view === "quality" && (
        <p className="sub tab-note">
          優良銘柄: 非減配{criteria.min_nocut_years}年以上・連続増配{criteria.min_increase_years}年以上(決算期ごとに数えます)で、配当性向{criteria.max_payout}%以下・ROE{criteria.min_roe}%以上・時価総額{criteria.min_market_cap_oku}億円以上・1日の売買代金{criteria.min_turnover_man}万円以上(取れない場合は除きません)、
          かつ買い時スコアの警告(直近の決算期の純利益がマイナス〈赤字〉、直近3年以内の減配など)がない銘柄です。
          配当の実績を重視した列で表示します。機械的な目安で、将来の増配を保証するものではありません。
        </p>
      )}
      <FilterBar collapsible={layout !== "legacy"} filters={effective} onChange={(f) => onPrefs({ ...prefs, filters: { ...f, onlyQuality: false } })} />
      {layout !== "simple" && <p className="sub scroll-hint">← 横にスクロールすると、続きの列が見えます{layout === "full" ? "(銘柄は左に固定)" : ""}</p>}
      <StockTable rows={rows} view={view} layout={layout} priceDate={priceDate} favs={favs} onSort={onSort} onToggleFav={onToggleFav} onOpen={onOpen} />
    </section>
  );
}
