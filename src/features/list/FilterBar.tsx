import { useState } from "react";
import type { Filters } from "../../lib/stocks";
import type { Size, Style } from "../../types";

const SIZES: Size[] = ["大型", "中型", "小型"];
const STYLES: Style[] = ["ディフェンシブ", "中間", "景気敏感"];

interface Props {
  filters: Filters;
  onChange: (next: Filters) => void;
  /** 優良銘柄の数(「優良のみ」の横に出す) */
  qualityCount?: number;
  /** ウォッチ銘柄の数(「ウォッチ銘柄のみ」の横に出す) */
  watchCount?: number;
}

export default function FilterBar({ filters: f, onChange, qualityCount, watchCount }: Props) {
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => onChange({ ...f, [k]: v });
  // 狭い画面では、よく使う条件だけを出し、残りは「もっと絞り込む」にたたむ(表を、すぐ見えるようにするため)
  const [open, setOpen] = useState(() => typeof window === "undefined" || !window.matchMedia("(max-width: 700px)").matches);
  const active = (f.size ? 1 : 0) + (f.style ? 1 : 0) + (f.minNocut > 0 ? 1 : 0) + (f.minCap > 0 ? 1 : 0);
  return (
    <div className="toolbar">
      <input type="search" placeholder="銘柄名・コードで検索" value={f.query} onChange={(e) => set("query", e.target.value)} />
      <label>最低利回り <input type="number" step="0.5" min="0" value={f.minYield}
        onChange={(e) => set("minYield", Number(e.target.value) || 0)} />%</label>
      <label><input type="checkbox" checked={f.onlyBuy} onChange={(e) => set("onlyBuy", e.target.checked)} /> 有望のみ</label>
      <label><input type="checkbox" checked={f.onlyQuality} onChange={(e) => set("onlyQuality", e.target.checked)} /> 優良のみ{qualityCount !== undefined && <span className="cnt">({qualityCount})</span>}</label>
      <label>利回りの背景 <select value={f.cause} onChange={(e) => set("cause", e.target.value as Filters["cause"])}
        title="増配: 直近の決算期に配当が10%以上増えた / 株価の下落: 1年で25%以上、または3年の高値から40%以上下がった">
        <option value="">すべて</option><option value="increase">増配</option><option value="drop">株価の下落</option>
      </select></label>
      <label title="tickers.json に載せている、いつも取得する銘柄"><input type="checkbox" checked={f.onlyWatch} onChange={(e) => set("onlyWatch", e.target.checked)} /> ウォッチ銘柄のみ{watchCount !== undefined && watchCount > 0 && <span className="cnt">({watchCount})</span>}</label>
      <label><input type="checkbox" checked={f.onlyFav} onChange={(e) => set("onlyFav", e.target.checked)} /> ★お気に入りのみ</label>
      <button type="button" className="more-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "▲ 閉じる" : `▼ もっと絞り込む${active > 0 ? `(${active})` : ""}`}
      </button>
      {open && <>
      <label>規模 <select value={f.size} onChange={(e) => set("size", e.target.value as Filters["size"])}>
        <option value="">すべて</option>{SIZES.map((v) => <option key={v}>{v}</option>)}
      </select></label>
      <label>景気区分 <select value={f.style} onChange={(e) => set("style", e.target.value as Filters["style"])}>
        <option value="">すべて</option>{STYLES.map((v) => <option key={v}>{v}</option>)}
      </select></label>
      <label>最低非減配 <input type="number" step="1" min="0" value={f.minNocut}
        onChange={(e) => set("minNocut", Number(e.target.value) || 0)} />年</label>
      <label>最低時価総額 <input type="number" step="100" min="0" value={f.minCap}
        onChange={(e) => set("minCap", Number(e.target.value) || 0)} />億円</label>
      </>}
    </div>
  );
}
