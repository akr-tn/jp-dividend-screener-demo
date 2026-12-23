import { useMemo, useState } from "react";
import type { Stock } from "../../types";
import { cutAlert } from "../../lib/cutAlert";
import { md, price } from "../../lib/format";
import type { DisclosureData } from "../../lib/notice";
import { failed, pick, priceNotes, rowsOf, searchRows, stateText, type TestData, type TestRow } from "../../lib/testView";
import { causeBadges } from "../../lib/wording";
import { useTestView } from "../../hooks/useTestView";
import TierBadge from "../list/TierBadge";

interface Props {
  stocks: Stock[];
  priceDate: string | null;
  disclosures: DisclosureData | null;
  /** ウォッチ・保有・お気に入りの銘柄 */
  mine: ReadonlySet<string>;
  onOpen: (code: string) => void;
}

/** 1銘柄のカード。見出しに、株価と目安株価。根拠は、開いて見る */
function Card({ r, data, mine, onOpen, showState = false }: { r: TestRow; data: TestData; mine: boolean; onOpen: (code: string) => void; showState?: boolean }) {
  const { s, j } = r;
  const m = s.metrics;
  const pass = j.ok.filter(Boolean).length;
  const drop = causeBadges(m).find((b) => b.key === "drop");
  const miss = failed(j, data.conditions);
  return (
    <li className={`tv-card tv-${j.st}`}>
      <div className="tv-head">
        <button type="button" className="tv-name" onClick={() => onOpen(s.code)} title="詳細を開く">{s.name}</button>
        <span className="sub">{s.code}{s.sector ? `・${s.sector}` : ""}{mine ? "・★自分の銘柄" : ""}</span>
        {drop && <span className={"c-badge c-drop" + (drop.weak ? " weak" : "")} title={drop.title}>{drop.text}</span>}
      </div>
      {showState && <p className={`tv-state tv-st-${j.st}`}>{stateText(j)}</p>}
      <dl className="tv-nums">
        <div><dt>いまの株価</dt><dd>{price(m.price)}</dd></div>
        <div><dt>目安株価</dt><dd>{j.t ? `${price(Math.floor(j.t.px))}以下` : "-"}</dd></div>
        <div><dt>利回り</dt><dd>{j.t ? `${j.t.now.toFixed(2)}%` : "-"}</dd></div>
      </dl>
      <p className="tv-why">{priceNotes(j)[0]}{j.since && j.st !== "ng" ? <span className="sub">({md(j.since)}の株価から「{stateText(j)}」)</span> : null}</p>
      <details>
        <summary>根拠を見る(長期保有の条件 {pass}/{j.ok.length})</summary>
        <h4>長く持てるか</h4>
        <ul className="tv-cond">
          {data.conditions.map((c, i) => (
            <li key={c} className={j.ok[i] ? "ok" : j.ok[i] === null ? "na" : "no"}>
              <span aria-label={j.ok[i] ? "満たす" : j.ok[i] === null ? "確認できない" : "満たさない"}>{j.ok[i] ? "✓" : j.ok[i] === null ? "?" : "✕"}</span> {c}<span className="sub"> {j.v[i]}</span>
            </li>
          ))}
        </ul>
        <h4>今安いか</h4>
        <ul className="tv-cond">
          {j.t && <li>目安株価 {price(Math.floor(j.t.px))} = 1株配当 {j.t.dv}円({j.t.src === "company" ? "会社予想" : j.t.src === "special" ? "特別配当などを除いた、続くとみられる額" : "会社予想がなく、実績とYahooの予想の低い方"}) ÷ 目安利回り {j.t.y.toFixed(2)}%{j.t.floor ? "(下限)" : ""}</li>}
          {priceNotes(j).map((t) => <li key={t}>{t}</li>)}
        </ul>
        <p className="sub">いまの判定(ほかのタブ): <TierBadge s={s} /></p>
      </details>
      {j.st === "ng" && miss.length > 0 && <p className="tv-miss">満たさない条件: {miss.join(" / ")}</p>}
    </li>
  );
}

/** 「ピックアップ」タブ: 今日の買い時を、最初に見せる画面。判定も、このタブだけの新しいもの(pipeline/testview.py) */
export default function TestView({ stocks, priceDate, disclosures, mine, onOpen }: Props) {
  const { data, loaded } = useTestView();
  const [q, setQ] = useState("");
  const rows = useMemo(() => (data ? rowsOf(stocks, data) : []), [stocks, data]);
  const [buy, near, wait] = useMemo(() => [pick(rows, "buy"), pick(rows, "near"), pick(rows, "wait")], [rows]);
  const cuts = useMemo(() => stocks.flatMap((s) => {
    const a = mine.has(s.code) ? cutAlert(s, disclosures?.items) : null;
    return a?.level === "red" ? [{ s, a }] : [];
  }), [stocks, mine, disclosures]);
  if (!loaded) return <p className="empty">読み込み中…</p>;
  if (!data) return <p className="empty">データが、まだありません。次の更新で作られます。</p>;
  const found = searchRows(rows, q);
  const card = (r: TestRow, showState = false) => <Card key={r.s.code} r={r} data={data} mine={mine.has(r.s.code)} onOpen={onOpen} showState={showState} />;
  const { years, top_pct, min_yield, near_pct, crash_3y, crash_1y, min_grow } = data.rules;
  return (
    <div className="tv">
      <p className="sub">長く持てる条件を満たし、いま安い銘柄を選びます。判定と目安株価は、このタブだけの計算で、ほかのタブとは違うことがあります。</p>

      <section>
        <h2>今日の買い時 <b>{buy.length}</b>銘柄</h2>
        <p className="sub">{priceDate ? `${priceDate} の株価で判定。` : ""}長期保有の条件をすべて満たし、株価が目安まで下がっている銘柄です。</p>
        {buy.length === 0 ? <p className="empty">いま、買い時の銘柄はありません。下の「あと少し」を見てください。</p> : <ul className="tv-list">{buy.map((r) => card(r))}</ul>}
      </section>

      <section>
        <h2>減配に注意 <b>{cuts.length}</b>銘柄</h2>
        <p className="sub">ウォッチ・保有・お気に入りの{mine.size}銘柄のうち、減配や無配の予想・発表があるものです。</p>
        {cuts.length > 0 && <ul className="tv-cuts">{cuts.map(({ s, a }) => (
          <li key={s.code}><button type="button" className="tv-name" onClick={() => onOpen(s.code)}>{s.name}</button> <span className="c-badge c-drop">{a.label}</span><p>{a.reason}</p></li>
        ))}</ul>}
      </section>

      <section>
        <h2>あと少し <b>{near.length}</b>銘柄</h2>
        <p className="sub">長期保有の条件を満たし、あと{near_pct}%以内の値下がりで、目安株価に届く銘柄です。</p>
        {near.length > 0 && <ul className="tv-list">{near.map((r) => card(r))}</ul>}
      </section>

      <section>
        <h2>銘柄を調べる</h2>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="コードか銘柄名" aria-label="コードか銘柄名で調べる" />
        {q.trim() !== "" && (found.length === 0 ? <p className="empty">見つかりません。</p> : <ul className="tv-list">{found.map((r) => card(r, true))}</ul>)}
      </section>

      <details className="tv-more">
        <summary>長く持てるが、まだ安くない銘柄({wait.length})</summary>
        <ul className="tv-wait">
          {wait.map(({ s, j }) => (
            <li key={s.code}><button type="button" className="tv-name" onClick={() => onOpen(s.code)}>{s.name}</button>
              <span className="sub">{j.t ? `いま${price(s.metrics.price)} / 目安${price(Math.floor(j.t.px))}以下${j.hold.length ? `(${j.hold.join("、")})` : j.t.drop <= 0 ? "(PER・PBRでは、割安と確かめられない)" : ""}` : j.no}</span></li>
          ))}
        </ul>
      </details>

      <details className="tv-more">
        <summary>判定のしかた</summary>
        <ul className="tv-cond">
          <li>長く持てるか: 次をすべて満たすこと。{data.conditions.join("、")}。確認できない項目があれば、合格にしません。</li>
          <li>目安株価: 今期の1株配当 ÷ 目安利回り。目安利回りは、直近{years}年でその銘柄の利回りが高かった上位{top_pct}%の線で、{min_yield}%を下回るときは{min_yield}%を使います。</li>
          <li>買い時: 長く持てる銘柄のうち、株価が目安株価以下で、PERかPBRが、過去の自分の中央値以下のもの。急落中(3年の高値から{crash_3y}%以上、または1年前から{crash_1y}%以上の値下がり)と、5年の増配が年{min_grow}%未満の銘柄は、除きます。</li>
          <li>減配の検証(2021〜2025年、配当のある3,214社): 利回り3%以上の銘柄が翌期に減配した割合は、長期保有の条件に合格で2.2%(182件)、不合格で11.0%(3,793件)でした。</li>
          <li>買い時の検証(2021年3月〜、非減配10年以上): 目安に届き、急落中でなく、増配が年5%以上の銘柄は、1年後の配当込みリターンが、同じ時期の全体の平均を7.5ポイント上回りました(目安に届いただけなら5.5ポイント)。</li>
          <li>検証の限界: 利回り3%以上というだけでも5.5ポイント上回り、目安株価の上乗せは、はっきりしません。長期保有の条件に合格した銘柄だけで見ると、目安に届いても、全体の平均と同じでした(223件)。株価が上がった時期のデータで、上場廃止の会社は入っていません。投資の助言ではありません。</li>
        </ul>
      </details>
    </div>
  );
}
