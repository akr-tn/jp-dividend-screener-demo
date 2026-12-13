import type { Point } from "../../types";
import { BB_K, BB_PERIOD, bbPosition, bollinger } from "../../lib/bollinger";
import LineChart from "./LineChart";

/**
 * 株価の推移のグラフ(日本株・米国ETFの詳細で共通)に、ボリンジャーバンド(週足の20週移動平均 ±2σ)を重ねる。
 * 参考の表示で、判定・点数には使わない。履歴が20週に満たないときは、帯を出さない。
 */
export default function PriceChart({ points }: { points: Point[] }) {
  const bb = bollinger(points);
  const pos = bbPosition(points, bb);
  return (
    <>
      <LineChart points={points} envelope={bb.length > 1 ? { points: bb } : undefined} />
      {bb.length > 1 && (
        <p className="sub yl-note">
          帯は、ボリンジャーバンド(週足の{BB_PERIOD}週移動平均(点線)±{BB_K}σ)。正規分布なら、株価の約95%が帯に収まります。
          {pos.z != null && pos.b != null && (
            <> いまは、移動平均から{pos.z >= 0 ? "+" : "−"}{Math.abs(pos.z).toFixed(1)}σ({pos.b > 1 ? "上の線の外" : pos.b < 0 ? "下の線の外" : `帯の中で下から${Math.round(pos.b * 100)}%の位置。0%=下の線、100%=上の線`})。</>
          )}
          {" "}下の線に近いほど、直近の値動きから見て売られすぎ寄り、上の線に近いほど買われすぎ寄りです。参考の表示で、判定・点数には使いません。
        </p>
      )}
    </>
  );
}
