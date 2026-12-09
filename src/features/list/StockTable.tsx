import type { Stock } from "../../types";
import { inBuyZone, isHighDev, isStalePrice, type SortKey } from "../../lib/stocks";
import { fmt, md, price } from "../../lib/format";

const columns: { key: SortKey; label: string; numeric?: boolean }[] = [
  { key: "fav", label: "" },
  { key: "code", label: "コード" },
  { key: "name", label: "銘柄" },
  { key: "sector", label: "業種" },
  { key: "size", label: "規模" },
  { key: "style", label: "景気区分" },
  { key: "price", label: "株価", numeric: true },
  { key: "yield", label: "利回り", numeric: true },
  { key: "avg", label: "平均利回り", numeric: true },
  { key: "yieldDev", label: "利回り偏差値", numeric: true },
  { key: "buyYield", label: "買い時利回り", numeric: true },
  { key: "toBuy", label: "買い時株価", numeric: true },
  { key: "inc", label: "連続増配", numeric: true },
  { key: "nocut", label: "非減配", numeric: true },
  { key: "payout", label: "配当性向", numeric: true },
  { key: "per", label: "PER", numeric: true },
  { key: "pbr", label: "PBR", numeric: true },
  { key: "score", label: "買い時スコア", numeric: true },
];

interface Props {
  rows: Stock[];
  priceDate: string | null;
  favs: ReadonlySet<string>;
  onSort: (key: SortKey) => void;
  onToggleFav: (code: string) => void;
  onOpen: (code: string) => void;
}

export default function StockTable({ rows, priceDate, favs, onSort, onToggleFav, onOpen }: Props) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={c.numeric ? "n" : undefined} onClick={() => onSort(c.key)}>
                {c.label}
                {c.key === "price" && priceDate && <div className="th-sub">{md(priceDate)}時点</div>}
              </th>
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
                <td>
                  {s.size ?? "-"}
                  {s.size && s.size_basis === "時価総額" && <span className="sub" title="JPXの規模区分がないため、時価総額からの目安です"> *</span>}
                </td>
                <td>{s.style ? <span className={`style style-${s.style}`}>{s.style}</span> : "-"}</td>
                <td className="n">
                  {price(m.price)}
                  {isStalePrice(s, priceDate) && <div className="sub stale" title="他の銘柄より古い株価です(取引停止・取得の遅れなど)">{md(m.price_date)}時点</div>}
                </td>
                <td className={"n" + (inBuyZone(s) ? " in-zone" : "")}><b>{fmt(m.yield, 2, "%")}</b></td>
                <td className="n">{fmt(m.yield_avg, 2, "%")}</td>
                <td className={"n" + (isHighDev(s) ? " in-zone" : "")} title="過去の月末利回りの平均を50とした偏差値(60以上は平均より1標準偏差以上高い)">{fmt(m.yield_dev, 0)}</td>
                <td className="n">{fmt(m.buy_yield, 2, "%")}</td>
                <td className="n">
                  {m.buy_price == null ? "-" : price(m.buy_price)}
                  {m.to_buy_pct != null && (
                    <div className={"sub" + (inBuyZone(s) ? " in-zone" : "")}>
                      {inBuyZone(s) ? "買い時圏" : `あと▲${m.to_buy_pct.toFixed(1)}%`}
                    </div>
                  )}
                </td>
                <td className="n">{m.increase_years}年</td>
                <td className="n">{m.nocut_years}年</td>
                <td className="n">{fmt(m.payout, 0, "%")}</td>
                <td className="n">{fmt(m.per, 1)}</td>
                <td className="n">{fmt(m.pbr, 2)}</td>
                <td className="n">{s.signal.warnings.length > 0 && <span className="warn-mark" title={s.signal.warnings.join("\n")}>⚠</span>}{s.signal.score} <span className={`badge b-${s.signal.label}`}>{s.signal.label}</span></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
