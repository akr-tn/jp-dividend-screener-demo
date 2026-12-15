import { useMemo } from "react";
import { PRESETS, presetConditions, presetCounts, presetOf, type PresetId } from "../../lib/presets";
import type { Stock } from "../../types";

interface Props {
  /** 数を数える対象(「すべて」なら全銘柄、ウォッチ銘柄のタブならウォッチ銘柄) */
  stocks: Stock[];
  active: PresetId | "";
  onPick: (id: PresetId) => void;
  onClear: () => void;
}

/** ワンクリックの絞り込み。押すと、いまの絞り込みを置き換える。もう一度押すと、外れる */
export default function PresetBar({ stocks, active, onPick, onClear }: Props) {
  const counts = useMemo(() => presetCounts(stocks), [stocks]);
  const current = active ? presetOf(active) : null;
  return (
    <div className="preset-area">
      <div className="presets" role="group" aria-label="ワンクリック絞り込み">
        <span className="presets-l">ワンクリック絞り込み</span>
        {PRESETS.map((p) => (
          <button key={p.id} type="button" className={active === p.id ? "on" : ""} aria-pressed={active === p.id}
            title={`${p.hint}\n条件: ${presetConditions(p)}`} onClick={() => (active === p.id ? onClear() : onPick(p.id))}>
            {p.label}<span className="cnt">({counts[p.id]})</span>
          </button>
        ))}
      </div>
      {current && <p className="sub preset-note">
        <b>{current.label}</b>: {presetConditions(current)}。{current.hint}。値が取れない項目がある銘柄は、除かれます。(絞り込みは、検索などと組み合わせられます)
      </p>}
    </div>
  );
}
