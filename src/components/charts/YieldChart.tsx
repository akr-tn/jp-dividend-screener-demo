import { useState } from "react";
import type { Point } from "../../types";
import { DEFAULT_LINE_PERIOD, avg5Count, avg5y, freqLabel, sigmaInfo, spanYears, yieldGuideLines, type LinePeriod } from "../../lib/yieldLines";
import { fmt } from "../../lib/format";
import { yRange } from "./layout";
import LineChart, { type Band } from "./LineChart";

/**
 * 利回りの推移のグラフ(日本株・米国ETFの詳細で共通)。
 * 線は、期間ごとに、平均と、過去の順位(目安ライン=上位20%・上位10%・上位5%)。背景の色は、σ(平均+1σ・2σ・3σ)。
 * 線の期間(10年・5年)は、グラフの下の切り替えで選べる(選んだものは、このブラウザに覚えておく)。背景のσの帯は、いつも全期間。
 */
const PERIOD_KEY = "yield-lines-v3";

function loadPeriod(): LinePeriod {
  try {
    const v = JSON.parse(localStorage.getItem(PERIOD_KEY) ?? "null");
    if (v === 5 || v === 10) return v;
  } catch { /* 読めなければ、既定 */ }
  return DEFAULT_LINE_PERIOD;
}

export default function YieldChart({ points, avg, buyYield }: { points: Point[]; avg: number | null | undefined; buyYield: number | null | undefined }) {
  const [period, setPeriod] = useState<LinePeriod>(loadPeriod);
  const choose = (p: LinePeriod) => {
    setPeriod(p);
    try { localStorage.setItem(PERIOD_KEY, JSON.stringify(p)); } catch { /* 保存できなくても、表示は切り替える */ }
  };
  const lines = yieldGuideLines(points, avg, buyYield, period);
  const years = spanYears(points);
  const has5 = avg5y(points) != null;
  // 5年のときは、5年の始まり(直近60か月の最初の月)に、縦線を引く
  const startMark = period === 5 && has5 ? { date: points[points.length - avg5Count(points)][0], label: `5年の始まり ${points[points.length - avg5Count(points)][0].slice(0, 7).replace("-", "/")}` } : undefined;
  const info = sigmaInfo(points);
  const bands: Band[] = info ? info.bands.map((b) => ({ from: b.from, to: b.to, opacity: b.opacity })) : [];
  // グラフの縦軸に入る帯だけを、凡例に値つきで出す(入らない帯は、「グラフの範囲外」)
  const { lo, hi } = yRange(points.map((p) => p[1]), lines.map((l) => l.value));
  const latest = points[points.length - 1];
  return (
    <>
      {latest && <p className="yl-latest">最新 <b>{fmt(latest[1], 2, "%")}</b> <span className="sub">({latest[0].replaceAll("-", "/")}時点)</span></p>}
      <LineChart points={points} lines={lines} bands={bands} startMark={startMark} unit="%" />
      {has5 && (
        <div className="yl-opts" role="group" aria-label="線の期間">
          <span className="sub">線の期間</span>
          <span className="ccy-switch">
            <button type="button" className={period === 10 ? "on" : ""} aria-pressed={period === 10} onClick={() => choose(10)}>{years >= 2 ? `${years}年` : "全期間"}</button>
            <button type="button" className={period === 5 ? "on" : ""} aria-pressed={period === 5} onClick={() => choose(5)}>5年</button>
          </span>
        </div>
      )}
      <p className="sub yl-note">このグラフの利回りは、<b>直近12か月の実績</b>の配当(各時点までの12か月に払われた分)÷ その時点の株価です。予想の配当は使っていません。</p>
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
            {period === 5 && has5 && <>線(平均・目安・上位)は、直近5年から出した値です。背景の色は、全期間のままです。{" "}</>}
            背景の色は、σ(この推移の{freqLabel(points) === "月末" ? "月末" : freqLabel(points) === "週ごと" ? "週末" : "日々の"}利回りの標準偏差 {fmt(info.sd, 2, "%")}、平均 {fmt(info.mean, 2, "%")})。濃いほど、平均から離れた高い利回りです。
            {info.z != null && <> いまは、平均{info.z >= 0 ? "+" : "−"}{Math.abs(info.z).toFixed(1)}σ。</>}
            {" "}正規分布なら、+1σを超えるのは約16%、+2σは約2%、+3σは約0.1%ですが、利回りは分布が偏るので、あくまで目安です。線は、過去の順位(上位N%)です。
          </p>
        </>
      )}
    </>
  );
}
