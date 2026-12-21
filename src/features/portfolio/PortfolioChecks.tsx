import { useDividendTarget } from "../../hooks/useDividendTarget";
import { jpy } from "../../lib/format";
import type { HoldingsSummary, Position } from "../../lib/holdings";
import { concentration, CONC, targetProgress } from "../../lib/portfolioRisk";

const MARK = { strong: "強い注意", warn: "注意", info: "参考" } as const;

/** 年間配当(税引後)の目標と、進み具合。目標は、このブラウザにだけ保存 */
export function TargetCard({ sum }: { sum: HoldingsSummary }) {
  const [target, setTarget] = useDividendTarget();
  const p = target ? targetProgress(sum, target) : null;
  return (
    <div className="card hold-div">
      <h3>年間配当の目標</h3>
      <label className="pf-target">税引後の年間配当
        <input type="number" inputMode="numeric" min={0} step={10000} value={target ?? ""} placeholder="例: 1000000" aria-label="年間配当(税引後)の目標(円)"
          onChange={(e) => setTarget(e.target.value === "" ? null : Math.max(0, Math.round(Number(e.target.value))))} /> 円
      </label>
      {!p ? <p className="sub">目標を入れると、いまの配当(税引後)との差と、あと、どれくらい投資すれば届くかの目安を出します。目標は、このブラウザにだけ保存します。</p> : (
        <>
          <div className="tg-bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.min(100, Math.round(p.pct))}>
            <span style={{ width: `${Math.min(100, p.pct)}%` }} />
          </div>
          <dl>
            <div><dt>いまの年間配当(税引後)</dt><dd><b>{jpy(sum.dividendAfterTax)}</b><span className="sub"> 目標の {p.pct.toFixed(0)}%</span></dd></div>
            <div><dt>目標まで</dt><dd>{p.remain > 0 ? jpy(p.remain) : "達成しています"}</dd></div>
            {p.need != null && <div><dt>追加の投資の目安</dt><dd>約{jpy(p.need)}<span className="sub"> いまの税引後利回りのまま</span></dd></div>}
          </dl>
          <p className="sub">配当は、いま選んでいる基準(実績/予想)・種類の保有で計算します。追加の投資額は、配当のある銘柄の、税引後の利回りが変わらない前提の目安です(将来は保証されません)。</p>
        </>
      )}
    </div>
  );
}

/** 集中リスク: 1つに偏りすぎていないか。決まった線で、気づくための目安 */
export function ConcentrationCard({ positions }: { positions: Position[] }) {
  const items = concentration(positions);
  return (
    <div className="card hold-div">
      <h3>集中リスク</h3>
      {items.length === 0 ? <p className="sub">目立った偏りは、見つかっていません。</p> : (
        <ul className="reasons pf-conc">
          {items.map((i) => <li key={i.id} className={i.level === "info" ? "miss" : "ng"}><b className={`conc-${i.level}`}>{MARK[i.level]}</b> {i.text}</li>)}
        </ul>
      )}
      <p className="sub">線の目安: 1銘柄 {CONC.top1Warn * 100}%(強い注意は{CONC.top1Strong * 100}%)・上位3銘柄 {CONC.top3 * 100}%・同じ業種 {CONC.group * 100}%・配当の1銘柄への依存 {CONC.divShare * 100}%・減配リスク「高」{CONC.highRisk * 100}%。偏りは、悪いとは限りません(高配当に絞るのは、意図したことでもあります)。気づくための目安で、投資の助言ではありません。</p>
    </div>
  );
}
