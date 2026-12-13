import type { Point } from "../../types";
import { sigmaInfo, yieldGuideLines } from "../../lib/yieldLines";
import { fmt } from "../../lib/format";
import { yRange } from "./layout";
import LineChart, { type Band } from "./LineChart";

/**
 * 利回りの推移のグラフ(日本株・米国ETFの詳細で共通)。
 * 線は、過去の順位(平均・目安ライン=上位25%・上位20%/15%/10%)。背景の色は、σ(平均+1σ・2σ・3σ)。切り替えなしで、両方が見える。
 */
export default function YieldChart({ points, avg, buyYield }: { points: Point[]; avg: number | null | undefined; buyYield: number | null | undefined }) {
  const lines = yieldGuideLines(points, avg, buyYield);
  const info = sigmaInfo(points);
  const bands: Band[] = info ? info.bands.map((b) => ({ from: b.from, to: b.to, opacity: b.opacity })) : [];
  // グラフの縦軸に入る帯だけを、凡例に値つきで出す(入らない帯は、「グラフの範囲外」)
  const { lo, hi } = yRange(points.map((p) => p[1]), lines.map((l) => l.value));
  return (
    <>
      <LineChart points={points} lines={lines} bands={bands} unit="%" />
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
