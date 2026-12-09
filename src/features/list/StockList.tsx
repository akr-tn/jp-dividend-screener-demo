import { useMemo, useState } from "react";
import type { Stock } from "../../types";
import { defaultDir, defaultFilters, filterStocks, sortStocks, type SortDir, type SortKey } from "../../lib/stocks";
import FilterBar from "./FilterBar";
import StockTable from "./StockTable";

interface Props {
  stocks: Stock[];
  /** 最新の株価の日付(テーブルの注記用) */
  priceDate: string | null;
  favs: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  onOpen: (code: string) => void;
}

export default function StockList({ stocks, priceDate, favs, onToggleFav, onOpen }: Props) {
  const [filters, setFilters] = useState(defaultFilters);
  const [sortKey, setSortKey] = useState<SortKey>("score");
  const [sortDir, setSortDir] = useState<SortDir>(-1);

  const rows = useMemo(
    () => sortStocks(filterStocks(stocks, filters, favs), sortKey, sortDir, favs),
    [stocks, filters, favs, sortKey, sortDir],
  );

  const onSort = (k: SortKey) => {
    if (k === sortKey) setSortDir((d) => (d === 1 ? -1 : 1));
    else { setSortKey(k); setSortDir(defaultDir(k)); }
  };

  return (
    <section>
      <FilterBar filters={filters} onChange={setFilters} />
      <StockTable rows={rows} priceDate={priceDate} favs={favs} onSort={onSort} onToggleFav={onToggleFav} onOpen={onOpen} />
    </section>
  );
}
