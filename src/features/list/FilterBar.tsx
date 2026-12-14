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
  /** 読み込んだ保有銘柄(日本株)の数。0 のときは「保有のみ」を選べない */
  heldCount?: number;
}

export default function FilterBar({ filters: f, onChange, qualityCount, heldCount = 0 }: Props) {
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => onChange({ ...f, [k]: v });
  // 狭い画面では、よく使う条件だけを出し、残りは「もっと絞り込む」にたたむ(表を、すぐ見えるようにするため)
  const [open, setOpen] = useState(() => typeof window === "undefined" || !window.matchMedia("(max-width: 700px)").matches);
  const active = (f.size ? 1 : 0) + (f.style ? 1 : 0) + (f.minNocut > 0 ? 1 : 0) + (f.minCap > 0 ? 1 : 0) + (f.minPass > 0 ? 1 : 0);
  return (
    <div className="toolbar">
      <input type="search" placeholder="銘柄名・コードで検索" value={f.query} onChange={(e) => set("query", e.target.value)} />
      <label>最低利回り <input type="number" step="0.5" min="0" value={f.minYield}
        onChange={(e) => set("minYield", Number(e.target.value) || 0)} />%</label>
      <label><input type="checkbox" checked={f.onlyBuy} onChange={(e) => set("onlyBuy", e.target.checked)} /> 候補以上のみ</label>
      <label><input type="checkbox" checked={f.onlyQuality} onChange={(e) => set("onlyQuality", e.target.checked)} /> 優良のみ{qualityCount !== undefined && <span className="cnt">({qualityCount})</span>}</label>
      <label>利回りの背景 <select value={f.cause} onChange={(e) => set("cause", e.target.value as Filters["cause"])}
        title="増配: 直近の決算期に配当が10%以上増えた / 株価の下落: 1年で25%以上、または3年の高値から30%以上下がった">
        <option value="">すべて</option><option value="increase">増配</option><option value="drop">株価の下落</option>
      </select></label>
      <label><input type="checkbox" checked={f.onlyFav} onChange={(e) => set("onlyFav", e.target.checked)} /> ★お気に入りのみ</label>
      <label title={heldCount > 0 ? "ポートフォリオのタブで読み込んだ、保有している日本株だけを出します" : "ポートフォリオのタブで、SBI証券の保有証券のCSVを読み込むと、使えます"}>
        <input type="checkbox" checked={f.onlyHeld && heldCount > 0} disabled={heldCount === 0} onChange={(e) => set("onlyHeld", e.target.checked)} /> 保有のみ<span className="cnt">({heldCount})</span>
      </label>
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
      <label title="チェックリスト(10項目)で、○(満たす)の数。判定できない項目は、数えません">チェック合格 <input type="number" step="1" min="0" max="10" value={f.minPass}
        onChange={(e) => set("minPass", Math.min(10, Math.max(0, Math.round(Number(e.target.value) || 0))))} />/10以上</label>
      </>}
    </div>
  );
}
