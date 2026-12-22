import { useState } from "react";
import type { Point, Technical } from "../../types";
import { BB_K, BB_PERIOD, bbPosition, bollinger } from "../../lib/bollinger";
import LineChart, { type Overlay } from "./LineChart";

/** 移動平均線の、表示の設定(色は、グラフの凡例とボタンの印で、そろえる) */
const MA_LINES = [
  { key: "d25", label: "25日線", color: "var(--warn)" },
  { key: "d75", label: "75日線", color: "var(--good)" },
  { key: "d200", label: "200日線", color: "var(--mix3)" },
] as const;
type MaKey = (typeof MA_LINES)[number]["key"];

const MA_KEY = "price-ma-v1";

/** 見せる線の選び(このブラウザに覚えておく)。初めては、3本とも出す */
function loadMa(): MaKey[] {
  try {
    const v = JSON.parse(localStorage.getItem(MA_KEY) ?? "null");
    if (Array.isArray(v)) return MA_LINES.map((l) => l.key).filter((k) => v.includes(k));
  } catch { /* 読めなければ、既定 */ }
  return MA_LINES.map((l) => l.key);
}

/**
 * 株価の推移のグラフ(日本株・米国ETFの詳細で共通)に、ボリンジャーバンド(週足の20週移動平均 ±2σ)を重ねる。
 * 日本株の詳細では、日足で計算した25日・75日・200日の移動平均線も、切り替えて重ねられる(ma を渡したとき)。
 * 参考の表示で、判定・点数には使わない。履歴が20週に満たないときは、帯を出さない。
 */
export default function PriceChart({ points, ma, unit = "円" }: { points: Point[]; ma?: Technical["ma"] | null; unit?: string }) {
  const bb = bollinger(points);
  const pos = bbPosition(points, bb);
  const [on, setOn] = useState<MaKey[]>(loadMa);
  const toggle = (k: MaKey) => {
    const next = on.includes(k) ? on.filter((x) => x !== k) : [...on, k];
    setOn(next);
    try { localStorage.setItem(MA_KEY, JSON.stringify(next)); } catch { /* 保存できなくても、表示は切り替える */ }
  };
  const usable = ma && MA_LINES.filter((l) => ma[l.key]?.length === points.length && ma[l.key].some((v) => v != null));
  const overlays: Overlay[] = usable ? usable.filter((l) => on.includes(l.key)).map((l) => ({ key: l.key, values: ma[l.key], color: l.color })) : [];
  return (
    <>
      <LineChart points={points} envelope={bb.length > 1 ? { points: bb } : undefined} overlays={overlays}
        format={(v) => `${v.toLocaleString("ja-JP", { maximumFractionDigits: 2 })}${unit}`} />
      {usable && usable.length > 0 && (
        <div className="ma-opts" role="group" aria-label="移動平均線">
          <span className="sub">移動平均線</span>
          {usable.map((l) => (
            <label key={l.key}>
              <input type="checkbox" checked={on.includes(l.key)} onChange={() => toggle(l.key)} />
              <span className="sw" style={{ background: l.color }} />
              {l.label}
            </label>
          ))}
        </div>
      )}
      {usable && usable.length > 0 && (
        <p className="sub yl-note">
          移動平均線は、日足の終値の単純平均です(25日=約1か月、75日=約3か月、200日=約10か月)。株価が線の上にあるほど、その期間の平均より高い位置です。
        </p>
      )}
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
