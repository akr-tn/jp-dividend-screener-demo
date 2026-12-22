import { useState } from "react";
import { useDividendTarget } from "../../hooks/useDividendTarget";
import { jpy } from "../../lib/format";
import type { HoldingsSummary, Position } from "../../lib/holdings";
import { concentration, CONC, targetProgress } from "../../lib/portfolioRisk";
import { dividendCalendar, type CalMode } from "../../lib/divCalendar";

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

const CAL_OPEN_KEY = "pf-cal-open";

/** 配当カレンダー: 保有の配当(税引後)を、月ごとに。各銘柄の、直近12か月の配当の月の割合で、いまの基準の年間配当を割り振る */
export function CalendarCard({ positions }: { positions: Position[] }) {
  const [mode, setMode] = useState<CalMode>("pay");
  // 表示・非表示(スマホでは縦に長いので、閉じられるようにする)。このブラウザに覚えておく。初めては、開いておく
  const [open, setOpen] = useState<boolean>(() => { try { return localStorage.getItem(CAL_OPEN_KEY) !== "0"; } catch { return true; } });
  const toggle = () => {
    const next = !open;
    setOpen(next);
    try { localStorage.setItem(CAL_OPEN_KEY, next ? "1" : "0"); } catch { /* 保存できなくても、表示は切り替える */ }
  };
  const [sel, setSel] = useState<number>(() => new Date().getMonth() + 1);   // 開いた月を、最初に選んでおく
  const cal = dividendCalendar(positions, mode);
  const picked = cal.months[sel - 1];
  const max = Math.max(...cal.months.map((c) => c.amount), 1);
  const empty = cal.months.filter((c) => c.amount <= 0).length;
  return (
    <div className="card cal-card">
      <div className="cal-head">
        <h3>月ごとの配当(税引後)</h3>
        <button type="button" className="cal-toggle" aria-expanded={open} aria-controls="cal-body" onClick={toggle}>{open ? "閉じる ▲" : "開く ▼"}</button>
      </div>
      {!open ? (
        <p className="sub">{cal.total > 0 ? `年間 ${jpy(cal.total)}(税引後)を、月ごとに出せます。` : "閉じています。"}「開く」で、月ごとの棒グラフと、月ごとの銘柄が出ます。</p>
      ) : <div id="cal-body">
      <div className="ccy-switch pf-switch" role="group" aria-label="月の見方">
        <button type="button" className={mode === "pay" ? "on" : ""} aria-pressed={mode === "pay"}
          title="日本株・J-REITは権利落ちの約3か月後、米国株・ETFは同じ月として、受け取る月を目安で出す" onClick={() => setMode("pay")}>受け取りの月(目安)</button>
        <button type="button" className={mode === "ex" ? "on" : ""} aria-pressed={mode === "ex"}
          title="権利落ち日の月(その前に買って持っている必要がある月)" onClick={() => setMode("ex")}>権利落ちの月</button>
      </div>
      {cal.total <= 0 ? <p className="sub">月ごとの配当を出せる銘柄が、ありません(古いデータ・配当のない銘柄だけのときは、次の更新から出ます)。</p> : (
        <>
          <div className="cal-bars" role="img" aria-label="月ごとの配当(税引後)">
            {cal.months.map((c) => (
              <button type="button" key={c.month} className={`cal-col${c.month === sel ? " sel" : ""}`} aria-pressed={c.month === sel}
                aria-label={`${c.month}月の銘柄を見る`} onClick={() => setSel(c.month)}>
                <span className="cal-amt">{c.amount > 0 ? jpy(c.amount).replace("¥", "") : ""}</span>
                <span className="cal-bar" style={{ height: `${Math.max(c.amount > 0 ? 3 : 0, (c.amount / max) * 100)}%` }} />
                <span className="cal-m">{c.month}月</span>
              </button>
            ))}
          </div>
          <div className="cal-month" aria-live="polite">
            <h4>{sel}月に{mode === "pay" ? "配当が入る(目安)" : "権利落ちする"}銘柄 <span className="sub">{picked.items.length > 0 ? `${picked.items.length}銘柄・${jpy(picked.amount)}` : ""}</span></h4>
            {picked.items.length === 0 ? <p className="sub">この月に{mode === "pay" ? "配当が入る" : "権利落ちする"}銘柄は、ありません。</p> : (
              <ul className="cal-list">
                {picked.items.map((i, k) => (
                  <li key={`${i.name}-${k}`}>
                    <span className="cal-nm">{i.name}</span>
                    <span className="cal-v">{jpy(i.amount)}</span>
                    <span className="sub cal-when">権利落ち {i.exMonth}月 → 受け取り {i.payMonth}月(目安)</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <p className="sub">{empty > 0 ? `配当のない月が${empty}か月あります。` : "すべての月に配当があります。"}月をタップすると、その月の銘柄が出ます。「権利落ち」の月までに買って持っている必要があります(日本株は、権利落ち日の前営業日が権利付き最終日)。</p>
        </>
      )}
      {cal.unknown.length > 0 && <p className="sub">月の情報がなく、割り振れていない銘柄: {cal.unknown.slice(0, 5).map((p) => p.name).join("・")}{cal.unknown.length > 5 ? ` ほか${cal.unknown.length - 5}銘柄` : ""}(次の更新で、月のデータが入ります)。</p>}
      <p className="sub">各銘柄の、直近12か月の配当の「月ごとの割合」で、いまの基準(実績/予想)の年間配当を割り振った目安です。特別配当があった年は、その月に偏ります。受け取りの月は、権利落ちからのずらしの目安で、実際の支払日とは、ずれることがあります。</p>
      </div>}
    </div>
  );
}
