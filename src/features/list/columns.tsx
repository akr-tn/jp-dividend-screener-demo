import type { ReactNode } from "react";
import type { Stock } from "../../types";
import { inBuyZone, isHighDev, isStalePrice, type SortKey } from "../../lib/stocks";
import { fmt, md, price, yen } from "../../lib/format";

/** 一覧の表示切り替え。all=すべての銘柄、quality=優良銘柄(配当の実績を重視した列構成) */
export type View = "all" | "quality";

export interface Ctx {
  priceDate: string | null;
  favs: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  /** 銘柄の列に、連続増配・非減配も出す(かんたん表示の優良銘柄。列を増やさず、スマホでも横に流さないため) */
  streakInName?: boolean;
  /** 株価・利回りの下に、買い時の株価・利回りも出す(かんたん表示。現在値と買い時の水準を、同じ場所で見比べるため) */
  showBuyLevel?: boolean;
}

interface Column {
  label: string;
  numeric?: boolean;
  /** 見出しの下に出す補足 */
  sub?: (ctx: Ctx) => ReactNode;
  /** セルのクラス(強調など) */
  cls?: (s: Stock) => string;
  title?: string;
  render: (s: Stock, ctx: Ctx) => ReactNode;
}

const COLUMNS: Record<SortKey, Column> = {
  fav: {
    label: "",
    render: (s, { favs, onToggleFav }) => {
      const fav = favs.has(s.code);
      return <span className={"star" + (fav ? " on" : "")}
        onClick={(e) => { e.stopPropagation(); onToggleFav(s.code); }}>{fav ? "★" : "☆"}</span>;
    },
  },
  stock: {
    label: "銘柄",
    cls: () => "stock-cell",
    render: (s, { favs, onToggleFav, streakInName }) => {
      const fav = favs.has(s.code);
      return (
        <div className="who">
          <span className={"star" + (fav ? " on" : "")} title="お気に入り"
            onClick={(e) => { e.stopPropagation(); onToggleFav(s.code); }}>{fav ? "★" : "☆"}</span>
          <div className="who-text">
            <div className="name-line">
              <b className="name-text" title={s.name}>{s.name}</b>
              {s.quality && <span className="q-badge" title="優良銘柄(非減配・連続増配が基準以上で、警告なし)">優良</span>}
            </div>
            <div className="sub">{s.code}{s.sector && <span className="sector-part"> · {s.sector}</span>}</div>
            {streakInName && <div className="sub narrow-only"><span className="nw">増配{s.metrics.increase_years}年</span> · <span className="nw">非減配{s.metrics.nocut_years}年</span></div>}
          </div>
        </div>
      );
    },
  },
  code: { label: "コード", render: (s) => s.code },
  name: { label: "銘柄", render: (s) => <>{s.name}{s.quality && <span className="q-badge" title="優良銘柄(非減配・連続増配が基準以上で、警告なし)">優良</span>}</> },
  sector: { label: "業種", render: (s) => s.sector ?? "-" },
  size: {
    label: "規模",
    render: (s) => (
      <>
        {s.size ?? "-"}
        {s.size && s.size_basis === "時価総額" && <span className="sub" title="JPXの規模区分がないため、時価総額からの目安です"> *</span>}
      </>
    ),
  },
  style: { label: "景気区分", render: (s) => (s.style ? <span className={`style style-${s.style}`}>{s.style}</span> : "-") },
  price: {
    label: "株価", numeric: true,
    sub: ({ priceDate }) => priceDate && <div className="th-sub">{md(priceDate)}時点</div>,
    render: (s, { priceDate, showBuyLevel }) => (
      <>
        {price(s.metrics.price)}
        {showBuyLevel && s.metrics.buy_price != null && <div className="sub" title="この株価まで下がると、利回りが買い時利回りになります">買い時 {price(s.metrics.buy_price)}</div>}
        {isStalePrice(s, priceDate) && <div className="sub stale" title="他の銘柄より古い株価です(取引停止・取得の遅れなど)">{md(s.metrics.price_date)}時点</div>}
      </>
    ),
  },
  yield: {
    label: "利回り", numeric: true, cls: (s) => (inBuyZone(s) ? "in-zone" : ""),
    render: (s, { showBuyLevel }) => (
      <>
        <b>{fmt(s.metrics.yield, 2, "%")}</b>
        {showBuyLevel && s.metrics.buy_yield != null && <div className="sub" title="過去5年の月末利回りの上位30%ライン。いまの利回りがこれ以上なら、緑で表示します">買い時 {fmt(s.metrics.buy_yield, 2, "%")}</div>}
      </>
    ),
  },
  avg: { label: "平均利回り", numeric: true, render: (s) => fmt(s.metrics.yield_avg, 2, "%") },
  yieldDev: {
    label: "利回り偏差値", numeric: true, cls: (s) => (isHighDev(s) ? "in-zone" : ""),
    title: "過去の月末利回りの平均を50とした偏差値(60以上は平均より1標準偏差以上高い)",
    render: (s) => fmt(s.metrics.yield_dev, 0),
  },
  buyYield: { label: "買い時利回り", numeric: true, render: (s) => fmt(s.metrics.buy_yield, 2, "%") },
  toBuy: {
    label: "買い時株価", numeric: true,
    render: (s) => {
      const m = s.metrics;
      return (
        <>
          {m.buy_price == null ? "-" : price(m.buy_price)}
          {m.to_buy_pct != null && !inBuyZone(s) && <div className="sub">あと▲{m.to_buy_pct.toFixed(1)}%</div>}
        </>
      );
    },
  },
  inc: { label: "連続増配", numeric: true, render: (s) => `${s.metrics.increase_years}年` },
  nocut: { label: "非減配", numeric: true, render: (s) => `${s.metrics.nocut_years}年` },
  cagr: { label: "増配率(年率)", numeric: true, title: "配当の年平均成長率", render: (s) => fmt(s.metrics.dividend_cagr, 1, "%") },
  payout: { label: "配当性向", numeric: true, render: (s) => fmt(s.metrics.payout, 0, "%") },
  roe: { label: "ROE", numeric: true, render: (s) => fmt(s.metrics.roe, 1, "%") },
  per: { label: "PER", numeric: true, render: (s) => fmt(s.metrics.per, 1) },
  pbr: { label: "PBR", numeric: true, render: (s) => fmt(s.metrics.pbr, 2) },
  cap: { label: "時価総額", numeric: true, title: "株価 × 発行済み株式数(Yahoo Finance)", render: (s) => yen(s.metrics.market_cap) },
  buy: {
    label: "買い時", numeric: true,
    title: "買い時スコアと判定。下の行は、買い時の利回りになる株価まであと何%下がればよいか",
    render: (s) => (
      <>
        {s.signal.warnings.length > 0 && <span className="warn-mark" title={s.signal.warnings.join("\n")}>⚠</span>}
        <span className={`badge b-${s.signal.label}`}>{s.signal.label}</span> <b>{s.signal.score}</b>
        {s.metrics.to_buy_pct != null && !inBuyZone(s) && (
          <div className="sub" title={s.metrics.buy_price == null ? undefined : `買い時株価 ${price(s.metrics.buy_price)}`}>
            あと▲{s.metrics.to_buy_pct.toFixed(1)}%
          </div>
        )}
      </>
    ),
  },
  score: {
    label: "買い時スコア", numeric: true,
    render: (s) => (
      <>
        {s.signal.warnings.length > 0 && <span className="warn-mark" title={s.signal.warnings.join("\n")}>⚠</span>}
        {s.signal.score} <span className={`badge b-${s.signal.label}`}>{s.signal.label}</span>
      </>
    ),
  },
};

export type Layout = "simple" | "full" | "legacy";

/**
 * 表示ごとの列の並び。
 * simple: 銘柄・株価・利回り・買い時(株価と利回りの下に、買い時の水準も出す)。スマホでも横にスクロールせず、買い時かどうかが一目で分かる。
 *         広い画面(1200px以上)では、規模・景気区分・連続増配・非減配の列も出す(WIDE_ONLY)
 * legacy: この変更の前の表(比較用)。fav・コード・銘柄名を別の列にし、固定もしない
 * full: すべての列(横に長いので、銘柄の列は左に固定する)。優良銘柄は、配当の実績(増配・非減配・増配率・配当性向)を前に出す
 */
/** かんたん表示で、広い画面(1200px以上)のときだけ出す列。狭い画面では隠す(横にスクロールさせないため) */
export const WIDE_ONLY: ReadonlySet<SortKey> = new Set<SortKey>(["size", "style", "inc", "nocut"]);

export const VIEW_COLUMNS: Record<Layout, Record<View, SortKey[]>> = {
  simple: {
    all: ["stock", "size", "style", "price", "yield", "inc", "nocut", "buy"],
    quality: ["stock", "size", "style", "price", "yield", "inc", "nocut", "buy"],     // 狭い画面では、増配・非減配は銘柄の列の下に出す(Ctx.streakInName)
  },
  legacy: {
    all: ["fav", "code", "name", "sector", "size", "style", "price", "yield", "avg", "yieldDev", "buyYield", "toBuy", "inc", "nocut", "score"],
    quality: ["fav", "code", "name", "sector", "size", "style", "price", "yield", "yieldDev", "inc", "nocut", "cagr", "payout", "roe", "toBuy", "score"],
  },
  full: {
    all: ["stock", "size", "style", "price", "yield", "avg", "yieldDev", "buyYield", "toBuy", "inc", "nocut", "score"],     // PER・PBR・配当性向は詳細画面で見る
    quality: ["stock", "size", "style", "price", "yield", "yieldDev", "inc", "nocut", "cagr", "payout", "roe", "toBuy", "score"],
  },
};

/** 切り替えたときの初期の並び順 */
export const VIEW_SORT: Record<View, SortKey> = { all: "score", quality: "inc" };

export const columnFor = (key: SortKey): Column => COLUMNS[key];
