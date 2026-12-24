import { useEffect, useRef, useState } from "react";
import type { Stock } from "../../types";
import { useBoard } from "../../hooks/useBoard";
import { changeLevel, chartLine, dayChange, UNIT_LABEL, UNIT_SPAN, type BoardSeries, type BoardUnit } from "../../lib/board";
import type { CutAlert } from "../../lib/cutAlert";
import { price } from "../../lib/format";
import CutAlertBadge from "./CutAlertBadge";
import TierBadge from "./TierBadge";

const STEP = 60;    // 一度に描く枚数(全銘柄を一度に描くと重いので、下まで来たら足す)

interface Props {
  rows: Stock[];
  unit: BoardUnit;
  onUnit: (u: BoardUnit) => void;
  theme: "light" | "navy";
  onTheme: (t: "light" | "navy") => void;
  alerts?: ReadonlyMap<string, CutAlert>;
  onOpen: (code: string) => void;
}

function Card({ s, series, change, alert, onOpen }: { s: Stock; series?: BoardSeries; change: number | null; alert?: CutAlert; onOpen: (code: string) => void }) {
  const dir = change == null || change === 0 ? "flat" : change > 0 ? "up" : "down";
  const target = s.metrics.buy_price;
  const c = chartLine(series?.v ?? [], target);
  return (
    <li>
      <button type="button" className={`bd-card bd-${dir} bd-l${changeLevel(change)}`} onClick={() => onOpen(s.code)}>
        <span className="bd-row">
          <span className="bd-name">{s.code} {s.name} <TierBadge s={s} /><CutAlertBadge a={alert} /></span>
          <span className="bd-price">{price(s.metrics.price)}</span>
        </span>
        <span className="bd-row">
          <span className="bd-yield">利回り <b>{s.metrics.yield == null ? "-" : `${s.metrics.yield.toFixed(2)}%`}</b></span>
          <span className="bd-change">{change == null ? "" : `前日比 ${change > 0 ? "+" : ""}${change.toFixed(2)}%`}</span>
        </span>
        {c.points ? (
          <svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">
            {c.targetY != null && <line x1="0" x2="100" y1={c.targetY} y2={c.targetY} />}
            <polyline points={c.points} />
          </svg>
        ) : <span className="bd-noline" />}
        <span className="bd-target">{target == null ? "" : `目安株価 ${price(target)}${c.targetY == null ? "(グラフの範囲の外)" : ""}`}</span>
      </button>
    </li>
  );
}

/** 一覧のチャート表示: 1銘柄=1枚。銘柄名・株価・利回りの下に、終値の折れ線(日足・週足・月足)と目安株価の点線。背景の色は前日比(上げ=赤・下げ=緑、大きいほど濃い) */
export default function ChartBoard({ rows, unit, onUnit, theme, onTheme, alerts, onOpen }: Props) {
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
        <div className="layout-toggle" role="group" aria-label="チャートの背景の切り替え">
          {(["light", "navy"] as const).map((t) => (
            <button key={t} type="button" className={theme === t ? "on" : ""} aria-pressed={theme === t} onClick={() => onTheme(t)}>{t === "light" ? "淡色" : "紺"}</button>
          ))}
        </div>
        <span className="sub">{UNIT_SPAN[unit]}の終値。背景は前日比(赤=上げ・緑=下げ、大きいほど濃い)。点線は目安株価</span>
      </div>
      {loaded && !data && <p className="empty">チャートのデータが、まだありません。次の更新で作られます。</p>}
      {rows.length === 0 && <p className="empty">該当する銘柄がありません。</p>}
      <ul className={`bd-list${theme === "navy" ? " bd-navy" : ""}`}>
        {rows.slice(0, count).map((s) => (
          <Card key={s.code} s={s} series={data?.s[s.code]} change={dayChange(daily?.s[s.code])} alert={alerts?.get(s.code)} onOpen={onOpen} />
        ))}
      </ul>
      {count < rows.length && <button ref={more} type="button" className="bd-more" onClick={() => setCount(count + STEP)}>さらに表示({rows.length - count}件)</button>}
    </>
  );
}
