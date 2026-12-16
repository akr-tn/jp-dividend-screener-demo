import { useState } from "react";
import type { Point } from "../../types";
import { DEFAULT_LINE_OPTS, avg5y, sigmaInfo, spanYears, yieldGuideLines, type LineOpts } from "../../lib/yieldLines";
import { fmt } from "../../lib/format";
import { yRange } from "./layout";
import LineChart, { type Band } from "./LineChart";

/**
 * 利回りの推移のグラフ(日本株・米国ETFの詳細で共通)。
 * 線は、平均(全期間・直近5年)と、過去の順位(目安ライン=上位20%・上位10%・上位5%)。背景の色は、σ(平均+1σ・2σ・3σ)。
 * 線は、グラフの下のチェックで、出すものを選べる(選んだものは、このブラウザに覚えておく)。
 */
const OPTS_KEY = "yield-lines-v1";

function loadOpts(): LineOpts {
  try {
    const o = JSON.parse(localStorage.getItem(OPTS_KEY) ?? "null");
    if (o && typeof o === "object") {
      const b = (v: unknown, d: boolean) => (typeof v === "boolean" ? v : d);
      return { avg: b(o.avg, true), avg5: b(o.avg5, false), target: b(o.target, true), extra: b(o.extra, true) };
    }
  } catch { /* 読めなければ、既定 */ }
  return DEFAULT_LINE_OPTS;
}

export default function YieldChart({ points, avg, buyYield }: { points: Point[]; avg: number | null | undefined; buyYield: number | null | undefined }) {
  const [opts, setOpts] = useState<LineOpts>(loadOpts);
  const toggle = (k: keyof LineOpts) => setOpts((o) => {
    const n = { ...o, [k]: !o[k] };
    try { localStorage.setItem(OPTS_KEY, JSON.stringify(n)); } catch { /* 保存できなくても、表示は切り替える */ }
    return n;
  });
  const lines = yieldGuideLines(points, avg, buyYield, opts);
  const years = spanYears(points);
  const has5 = avg5y(points) != null, hasTarget = buyYield != null;
  const info = sigmaInfo(points);
  const bands: Band[] = info ? info.bands.map((b) => ({ from: b.from, to: b.to, opacity: b.opacity })) : [];
  // グラフの縦軸に入る帯だけを、凡例に値つきで出す(入らない帯は、「グラフの範囲外」)
  const { lo, hi } = yRange(points.map((p) => p[1]), lines.map((l) => l.value));
  return (
    <>
      <LineChart points={points} lines={lines} bands={bands} unit="%" />
      <div className="yl-opts" role="group" aria-label="グラフに出す線">
        <label><input type="checkbox" checked={opts.avg} onChange={() => toggle("avg")} />{years >= 2 ? `${years}年平均` : "平均"}</label>
        {has5 && <label><input type="checkbox" checked={opts.avg5} onChange={() => toggle("avg5")} />5年平均</label>}
        {hasTarget && <label><input type="checkbox" checked={opts.target} onChange={() => toggle("target")} />目安ライン(上位20%)</label>}
        {hasTarget && <label><input type="checkbox" checked={opts.extra} onChange={() => toggle("extra")} />上位10%・5%</label>}
      </div>
      {info && (
        <>
          <ul className="yl-legend" aria-label="背景の色(σ)">
            {info.bands.map((b) => {
              const shown = b.from < hi && b.to > lo;
              return (
                <li key={b.label} className={shown ? "" : "off"}>
                  <span className="sw" style={{ background: `color-mix(in srgb, var(--good) ${Math.round(b.opacity * 100)}%, var(--card))` }} />
                  {b.label}{" "}
                  <span className="sub">{!shown ? "(グラフの範囲外)" : Number.isFinite(b.to) ? `${fmt(b.from, 2)}〜${fmt(b.to, 2, "%")}` : `${fmt(b.from, 2, "%")}〜`}</span>
                </li>
              );
            })}
          </ul>
          <p className="sub yl-note">
            背景の色は、σ(この推移の月末利回りの標準偏差 {fmt(info.sd, 2, "%")}、平均 {fmt(info.mean, 2, "%")})。濃いほど、平均から離れた高い利回りです。
            {info.z != null && <> いまは、平均{info.z >= 0 ? "+" : "−"}{Math.abs(info.z).toFixed(1)}σ。</>}
            {" "}正規分布なら、+1σを超えるのは約16%、+2σは約2%、+3σは約0.1%ですが、利回りは分布が偏るので、あくまで目安です。線は、過去の順位(上位N%)です。
          </p>
        </>
      )}
    </>
  );
}
