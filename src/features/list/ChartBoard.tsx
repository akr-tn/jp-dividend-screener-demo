import { useEffect, useRef, useState } from "react";
import type { Stock } from "../../types";
import { useBoard } from "../../hooks/useBoard";
import { areaPoints, dayChange, UNIT_LABEL, UNIT_SPAN, type BoardSeries, type BoardUnit } from "../../lib/board";
import type { CutAlert } from "../../lib/cutAlert";
import { price } from "../../lib/format";
import CutAlertBadge from "./CutAlertBadge";

const STEP = 60;    // 一度に描く枚数(全銘柄を一度に描くと重いので、下まで来たら足す)

interface Props {
  rows: Stock[];
  unit: BoardUnit;
  onUnit: (u: BoardUnit) => void;
  alerts?: ReadonlyMap<string, CutAlert>;
  onOpen: (code: string) => void;
}

function Card({ s, series, change, alert, onOpen }: { s: Stock; series?: BoardSeries; change: number | null; alert?: CutAlert; onOpen: (code: string) => void }) {
  const dir = change == null || change === 0 ? "flat" : change > 0 ? "up" : "down";
  const pts = series ? areaPoints(series.v) : "";
  return (
    <li>
      <button type="button" className={`bd-card bd-${dir}`} onClick={() => onOpen(s.code)}>
        {pts && (
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <polygon points={`0,100 ${pts} 100,100`} />
            <polyline points={pts} />
          </svg>
        )}
        <span className="bd-name">{s.code} {s.name}<CutAlertBadge a={alert} /></span>
        <span className="bd-price">{price(s.metrics.price)}</span>
        <span className="bd-sub">
          {change == null ? "" : `前日比 ${change > 0 ? "+" : ""}${change.toFixed(2)}%`}
          {s.metrics.yield != null && ` ・ 利回り ${s.metrics.yield.toFixed(2)}%`}
        </span>
      </button>
    </li>
  );
}

/** 一覧のチャート表示: 1銘柄=1枚。終値の塗りつぶしグラフ(日足・週足・月足)の上に、コード・名前・株価。色は前日比(上がった=赤、下がった=緑) */
export default function ChartBoard({ rows, unit, onUnit, alerts, onOpen }: Props) {
  const { data, loaded } = useBoard(unit);
  const { data: daily } = useBoard("d");
  const [count, setCount] = useState(STEP);
  const more = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const el = more.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const ob = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) setCount((c) => c + STEP); }, { rootMargin: "400px" });
    ob.observe(el);
    return () => ob.disconnect();
  }, [count, rows.length]);
  return (
    <>
      <div className="bd-bar">
        <div className="layout-toggle" role="group" aria-label="チャートの足の切り替え">
          {(["d", "w", "m"] as const).map((u) => (
            <button key={u} type="button" className={unit === u ? "on" : ""} aria-pressed={unit === u} onClick={() => onUnit(u)}>{UNIT_LABEL[u]}</button>
          ))}
        </div>
        <span className="sub">{UNIT_SPAN[unit]}の終値。色は前日比(赤=上げ・緑=下げ)</span>
      </div>
      {loaded && !data && <p className="empty">チャートのデータが、まだありません。次の更新で作られます。</p>}
      {rows.length === 0 && <p className="empty">該当する銘柄がありません。</p>}
      <ul className="bd-list">
        {rows.slice(0, count).map((s) => (
          <Card key={s.code} s={s} series={data?.s[s.code]} change={dayChange(daily?.s[s.code])} alert={alerts?.get(s.code)} onOpen={onOpen} />
        ))}
      </ul>
      {count < rows.length && <button ref={more} type="button" className="bd-more" onClick={() => setCount(count + STEP)}>さらに表示({rows.length - count}件)</button>}
    </>
  );
}
