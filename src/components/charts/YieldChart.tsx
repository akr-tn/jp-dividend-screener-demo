import type { Point } from "../../types";
import { useYieldLineMode } from "../../hooks/useYieldLineMode";
import { SIGMA_MIN_POINTS, sigmaInfo, yieldGuideLines, type LineMode } from "../../lib/yieldLines";
import { fmt } from "../../lib/format";
import LineChart from "./LineChart";

const MODES: { key: LineMode; label: string; hint: string }[] = [
  { key: "pct", label: "上位%", hint: "過去の順位(上位25%・20%・15%・10%)" },
  { key: "sigma", label: "σ", hint: "平均からのばらつき(平均+1σ・2σ・3σ)" },
];

/** 利回りの推移のグラフ。線の基準を、上位%(初期)とσで切り替えられる(日本株・米国ETFの詳細で共通) */
export default function YieldChart({ points, avg, buyYield }: { points: Point[]; avg: number | null | undefined; buyYield: number | null | undefined }) {
  const [mode, setMode] = useYieldLineMode();
  const lines = yieldGuideLines(points, avg, buyYield, mode);
  const info = mode === "sigma" ? sigmaInfo(points) : null;
  const hidden = info?.levels.filter((l) => !l.shown) ?? [];
  return (
    <>
      <div className="yl-bar">
        <span className="sub">線の基準</span>
        <span className="ccy-switch" role="group" aria-label="利回りの線の基準">
          {MODES.map((x) => (
            <button key={x.key} type="button" className={mode === x.key ? "on" : ""} aria-pressed={mode === x.key} title={x.hint} onClick={() => setMode(x.key)}>
              {x.label}
            </button>
          ))}
        </span>
      </div>
      <LineChart points={points} lines={lines} unit="%" />
      {mode === "sigma" && (
        <p className="sub yl-note">
          {info ? (
            <>
              σ は、この推移(月末の利回り)の標準偏差で、{fmt(info.sd, 2, "%")}。平均は {fmt(info.mean, 2, "%")}。
              {info.z != null && <> いまは、平均{info.z >= 0 ? "+" : "−"}{Math.abs(info.z).toFixed(1)}σ。</>}
              {hidden.length > 0 && <> 過去の最大({fmt(info.max, 2, "%")})を大きく超える線は、グラフから省いています({hidden.map((l) => `+${l.k}σ ${fmt(l.value, 2, "%")}`).join("・")})。</>}
              {" "}正規分布なら、+1σは上位約16%、+2σは上位約2%、+3σは上位約0.1%ですが、利回りは分布が偏るので、あくまで目安です。
            </>
          ) : (
            <>σの線は、推移が{SIGMA_MIN_POINTS}か月以上あるときだけ出せます。</>
          )}
        </p>
      )}
    </>
  );
}
