import type { Filters } from "../../lib/stocks";

interface Props {
  filters: Filters;
  onChange: (next: Filters) => void;
}

export default function FilterBar({ filters: f, onChange }: Props) {
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => onChange({ ...f, [k]: v });
  return (
    <div className="toolbar">
      <input type="search" placeholder="銘柄名・コードで検索" value={f.query} onChange={(e) => set("query", e.target.value)} />
      <label>最低利回り <input type="number" step="0.5" min="0" value={f.minYield}
        onChange={(e) => set("minYield", Number(e.target.value) || 0)} />%</label>
      <label>最低非減配 <input type="number" step="1" min="0" value={f.minNocut}
        onChange={(e) => set("minNocut", Number(e.target.value) || 0)} />年</label>
      <label><input type="checkbox" checked={f.onlyBuy} onChange={(e) => set("onlyBuy", e.target.checked)} /> 買い時のみ</label>
      <label><input type="checkbox" checked={f.onlyFav} onChange={(e) => set("onlyFav", e.target.checked)} /> ★お気に入りのみ</label>
    </div>
  );
}
