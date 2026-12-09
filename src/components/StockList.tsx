import { useMemo, useState } from "react";
import type { Stock } from "../types";
import { fmt, price } from "../format";

type SortKey =
  | "fav" | "code" | "name" | "sector" | "price" | "yield" | "avg"
  | "inc" | "nocut" | "payout" | "per" | "pbr" | "score";

const accessors: Record<SortKey, (s: Stock, fav: boolean) => number | string | null> = {
  fav: (_, fav) => (fav ? 1 : 0),
  code: (s) => s.code,
  name: (s) => s.name,
  sector: (s) => s.sector,
  price: (s) => s.metrics.price,
  yield: (s) => s.metrics.yield,
  avg: (s) => s.metrics.yield_avg5,
  inc: (s) => s.metrics.increase_years,
  nocut: (s) => s.metrics.nocut_years,
  payout: (s) => s.metrics.payout,
  per: (s) => s.metrics.per,
  pbr: (s) => s.metrics.pbr,
  score: (s) => s.signal.score,
};

const columns: { key: SortKey; label: string; numeric?: boolean }[] = [
  { key: "fav", label: "" },
  { key: "code", label: "コード" },
  { key: "name", label: "銘柄" },
  { key: "sector", label: "業種" },
  { key: "price", label: "株価", numeric: true },
  { key: "yield", label: "利回り", numeric: true },
  { key: "avg", label: "5年平均", numeric: true },
  { key: "inc", label: "連続増配", numeric: true },
  { key: "nocut", label: "非減配", numeric: true },
  { key: "payout", label: "配当性向", numeric: true },
  { key: "per", label: "PER", numeric: true },
  { key: "pbr", label: "PBR", numeric: true },
  { key: "score", label: "買い時スコア", numeric: true },
];

interface Props {
  stocks: Stock[];
  favs: Set<string>;
  onToggleFav: (code: string) => void;
  onOpen: (code: string) => void;
}

export default function StockList({ stocks, favs, onToggleFav, onOpen }: Props) {
  const [q, setQ] = useState("");
  const [minYield, setMinYield] = useState(0);
  const [minNocut, setMinNocut] = useState(0);
  const [onlyBuy, setOnlyBuy] = useState(false);
  const [onlyFav, setOnlyFav] = useState(false);
  const [sortKey, setSortKey] = useState<SortKey>("score");
  const [sortDir, setSortDir] = useState<1 | -1>(-1);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const get = accessors[sortKey];
    return stocks
      .filter((s) =>
        (!needle || (s.code + s.name).toLowerCase().includes(needle)) &&
        (s.metrics.yield ?? 0) >= minYield &&
        s.metrics.nocut_years >= minNocut &&
        (!onlyBuy || s.signal.label === "買い時") &&
        (!onlyFav || favs.has(s.code)))
      .sort((a, b) => {
        const x = get(a, favs.has(a.code)), y = get(b, favs.has(b.code));
        if (x == null) return 1;
        if (y == null) return -1;
        return (x > y ? 1 : x < y ? -1 : 0) * sortDir;
      });
  }, [stocks, favs, q, minYield, minNocut, onlyBuy, onlyFav, sortKey, sortDir]);

  const sortBy = (k: SortKey) => {
    if (k === sortKey) setSortDir((d) => (d === 1 ? -1 : 1));
    else { setSortKey(k); setSortDir(k === "name" || k === "code" || k === "sector" ? 1 : -1); }
  };

  return (
    <section>
      <div className="toolbar">
        <input type="search" placeholder="銘柄名・コードで検索" value={q} onChange={(e) => setQ(e.target.value)} />
        <label>最低利回り <input type="number" step="0.5" min="0" value={minYield}
          onChange={(e) => setMinYield(Number(e.target.value) || 0)} />%</label>
        <label>最低非減配 <input type="number" step="1" min="0" value={minNocut}
          onChange={(e) => setMinNocut(Number(e.target.value) || 0)} />年</label>
        <label><input type="checkbox" checked={onlyBuy} onChange={(e) => setOnlyBuy(e.target.checked)} /> 買い時のみ</label>
        <label><input type="checkbox" checked={onlyFav} onChange={(e) => setOnlyFav(e.target.checked)} /> ★お気に入りのみ</label>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.key} className={c.numeric ? "n" : undefined} onClick={() => sortBy(c.key)}>{c.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={columns.length}>該当する銘柄がありません</td></tr>}
            {rows.map((s) => {
              const m = s.metrics, fav = favs.has(s.code);
              return (
                <tr key={s.code} onClick={() => onOpen(s.code)}>
                  <td>
                    <span className={"star" + (fav ? " on" : "")}
                      onClick={(e) => { e.stopPropagation(); onToggleFav(s.code); }}>{fav ? "★" : "☆"}</span>
                  </td>
                  <td>{s.code}</td>
                  <td>{s.name}</td>
                  <td>{s.sector ?? "-"}</td>
                  <td className="n">{price(m.price)}</td>
                  <td className="n"><b>{fmt(m.yield, 2, "%")}</b></td>
                  <td className="n">{fmt(m.yield_avg5, 2, "%")}</td>
                  <td className="n">{m.increase_years}年</td>
                  <td className="n">{m.nocut_years}年</td>
                  <td className="n">{fmt(m.payout, 0, "%")}</td>
                  <td className="n">{fmt(m.per, 1)}</td>
                  <td className="n">{fmt(m.pbr, 2)}</td>
                  <td className="n">{s.signal.score} <span className={`badge b-${s.signal.label}`}>{s.signal.label}</span></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
