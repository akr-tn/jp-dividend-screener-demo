import { useMemo, useState } from "react";
import type { QualityCriteria, Stock } from "../../types";
import { defaultDir, defaultFilters, filterStocks, sortStocks, type SortDir, type SortKey } from "../../lib/stocks";
import FilterBar from "./FilterBar";
import StockTable from "./StockTable";
import { VIEW_SORT, type View } from "./columns";

interface Props {
  stocks: Stock[];
  /** 優良銘柄の基準(タブの説明用) */
  criteria: QualityCriteria;
  /** 最新の株価の日付(テーブルの注記用) */
  priceDate: string | null;
  favs: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  onOpen: (code: string) => void;
}

export default function StockList({ stocks, criteria, priceDate, favs, onToggleFav, onOpen }: Props) {
  const [view, setView] = useState<View>("all");
  const [filters, setFilters] = useState(defaultFilters);
  const [sortKey, setSortKey] = useState<SortKey>(VIEW_SORT.all);
  const [sortDir, setSortDir] = useState<SortDir>(defaultDir(VIEW_SORT.all));

  const effective = useMemo(() => ({ ...filters, onlyQuality: view === "quality" }), [filters, view]);
  const rows = useMemo(
    () => sortStocks(filterStocks(stocks, effective, favs), sortKey, sortDir, favs),
    [stocks, effective, favs, sortKey, sortDir],
  );
  const qualityCount = useMemo(() => stocks.filter((s) => s.quality).length, [stocks]);

  const onSort = (k: SortKey) => {
    if (k === sortKey) setSortDir((d) => (d === 1 ? -1 : 1));
    else { setSortKey(k); setSortDir(defaultDir(k)); }
  };
  const switchView = (v: View) => {
    setView(v);
    setSortKey(VIEW_SORT[v]);
    setSortDir(defaultDir(VIEW_SORT[v]));
  };

  return (
    <section>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={view === "all"} className={view === "all" ? "on" : ""} onClick={() => switchView("all")}>
          すべて<span className="cnt">{stocks.length}</span>
        </button>
        <button role="tab" aria-selected={view === "quality"} className={view === "quality" ? "on" : ""} onClick={() => switchView("quality")}>
          優良銘柄<span className="cnt">{qualityCount}</span>
        </button>
      </div>
      {view === "quality" && (
        <p className="sub tab-note">
          優良銘柄: 非減配{criteria.min_nocut_years}年以上・連続増配{criteria.min_increase_years}年以上で、買い時スコアの警告(赤字、配当性向100%超、直近の減配など)がない銘柄です。
          配当の実績を重視した列で表示します。機械的な目安で、将来の増配を保証するものではありません。
        </p>
      )}
      <FilterBar filters={effective} onChange={(f) => setFilters(f)} />
      <StockTable rows={rows} view={view} priceDate={priceDate} favs={favs} onSort={onSort} onToggleFav={onToggleFav} onOpen={onOpen} />
    </section>
  );
}
