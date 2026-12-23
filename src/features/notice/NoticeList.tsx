import { HeldBadge } from "../list/columns";
import { useMemo, useState } from "react";
import type { Label, Stock } from "../../types";
import { DISCLOSURE_TEXT, filterDisclosures, filterEvents, LIVE_METRICS, liveTone, liveValue, type LiveCheck, type DisclosureData, type DisclosureKind, type LiveMetricKey, type NoticeData, type NoticeEvent, type NoticeKind } from "../../lib/notice";
import { labelText } from "../../lib/wording";
import { updatedAt } from "../../lib/format";

/**
 * 通知のタグの色。種類は色で、良い・悪いは印(▲良い・▼悪い・!注意)で分ける。
 * 候補に到達=緑(一覧の「候補」と同じ緑)/ 目安利回りに到達=青 / 新しい警告=橙(赤は、悪化だけに使う)/
 * 判定の変化=上がった緑の枠・下がった赤の枠。
 */
const KINDS: { key: NoticeKind; text: string; title: string; mark: string; cls: string }[] = [
  { key: "cut", text: "減配・無配", title: "無配・減配予想・減配になった", mark: "▼", cls: "nt-k-down" },
  { key: "buy", text: "候補に到達", title: "総合判定が、候補(スコア70以上で、重要な条件を満たす)になった", mark: "▲", cls: "nt-k-buy" },
  { key: "target", text: "目安利回りに到達", title: "株価が下がるなどして、利回りが、目安利回り(買い時の利回り)以上になった", mark: "▲", cls: "nt-k-target" },
  { key: "warning", text: "新しい警告", title: "前の更新にはなかった警告(減配・赤字・配当性向・営業CF・FCFなど)が付いた", mark: "!", cls: "nt-k-warning" },
  { key: "risk", text: "減配リスクの変化", title: "減配リスク(低・中・高)が変わった。▼は危険が増えた(赤)・▲は減った(緑)。理由は、詳細の「減配リスク」", mark: "▲▼", cls: "nt-k-label" },
  { key: "label", text: "判定の変化", title: "総合判定(注目・様子見・見送りなど)が変わった。▲は上がった(緑)・▼は下がった(赤)", mark: "▲▼", cls: "nt-k-label" },
];

/** 一覧の判定のタグと、同じ形・同じ色(「注目 → 候補」) */
function LabelChange({ e }: { e: NoticeEvent }) {
  const tag = (l: Label) => <span className={`badge t-${labelText(l)}`}>{labelText(l)}</span>;
  return <>{tag(e.from!)} → {tag(e.to!)}</>;
}

/** タグ(種類の文字と、印・色)。判定の変化は、上がったか下がったかで、印と色が変わる */
function kindTag(e: NoticeEvent) {
  const k = KINDS.find((x) => x.key === e.kind)!;
  const dirKind = e.kind === "label" || e.kind === "risk";       // 判定の変化・減配リスクの変化は、良くなったか悪くなったかで、印と色が変わる
  const good = e.kind === "label" ? !!e.up : !e.worse;           // 判定は、上がったら良い。減配リスクは、危険が増えたら悪い
  const mark = dirKind ? (good ? "▲" : "▼") : k.mark;
  const cls = dirKind ? (good ? "nt-k-up" : "nt-k-down") : k.cls;
  const suffix = e.kind === "label" ? (e.up ? "(上昇)" : "(低下)") : e.kind === "risk" ? (e.worse ? "(悪化)" : "(改善)") : "";
  return <span className={`nt-kind ${cls}`} title={k.title}><b aria-hidden="true">{mark}</b> {k.text}{suffix}</span>;
}

/** 減配リスクの変化: 「低 → 中」(危険の点 1→3)。一覧の「減配リスク」のバッジと、同じ色 */
function RiskChange({ e }: { e: NoticeEvent }) {
  const tag = (l: string) => <span className={`c-badge ${l === "低" ? "c-increase" : l === "中" ? "c-check" : "c-drop"}`}>{l}</span>;
  const p = e.risk_pts;
  return <>{tag(e.risk_from ?? "-")} → {tag(e.risk_to ?? "-")}{p && p[0] != null && p[1] != null ? <span className="sub"> (危険の点 {p[0]}→{p[1]})</span> : null}</>;
}

function describe(e: NoticeEvent): string {
  if (e.kind === "cut") return e.reason ?? "";
  if (e.kind === "target") return `利回り ${e.yield?.toFixed(2) ?? "-"}% が、目安利回り ${e.buy_yield?.toFixed(2) ?? "-"}% に到達`;
  return (e.warnings ?? []).join(" / ");
}

interface Props {
  changes: NoticeData | null;
  loaded: boolean;
  live: LiveCheck | null;
  disclosures: DisclosureData | null;
  stocks: Stock[];
  watch: Set<string>;       // ウォッチ銘柄コード
  held: ReadonlySet<string>;   // 保有している日本株のコード
  onOpen: (code: string) => void;
}

/** 通知: 前回の更新からの変化(アプリ内だけ。外部への通知はしない)。直近の更新ごとにまとめ、初期は、ウォッチ銘柄だけ */
export default function NoticeList({ changes, loaded, live, disclosures, watch, held, onOpen }: Props) {
  const [scope, setScope] = useState<"watch" | "held" | "all">("watch");
  const filter = scope === "all" ? "all" : "mine";
  const mine = useMemo(() => (scope === "held" ? new Set(held) : watch), [scope, watch, held]);
  const [kinds, setKinds] = useState<Set<NoticeKind>>(new Set(KINDS.map((k) => k.key)));
  const runs = useMemo(() => (changes?.runs ?? []).map((r) => ({ ...r, shown: filterEvents(r.events, filter, mine, kinds) })), [changes, filter, mine, kinds]);
  if (!loaded) return <p className="empty">読み込み中…</p>;
  const toggle = (k: NoticeKind) => setKinds((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n; });
  return (
    <div className="notice">
      <p className="sub">更新のたびに、前回の更新との違いを記録します(直近10回分)。判定の変化は、終値で2営業日続いたものだけを出します。買い時と減配の知らせは、設定すると、Discordにも届きます。</p>
      <div className="toolbar">
        <div className="layout-toggle" role="group" aria-label="通知の範囲">
          <button type="button" className={scope === "watch" ? "on" : ""} aria-pressed={scope === "watch"} onClick={() => setScope("watch")}>ウォッチ({watch.size})</button>
          <button type="button" className={scope === "held" ? "on" : ""} aria-pressed={scope === "held"} onClick={() => setScope("held")}
            title="ポートフォリオのタブで読み込んだ保有銘柄(日本株)">保有({held.size})</button>
          <button type="button" className={scope === "all" ? "on" : ""} aria-pressed={scope === "all"} onClick={() => setScope("all")}>すべての銘柄</button>
        </div>
        {KINDS.map((k) => (
          <label key={k.key} title={k.title}><input type="checkbox" checked={kinds.has(k.key)} onChange={() => toggle(k.key)} /> <span className={`nt-mk ${k.cls}`} aria-hidden="true">{k.mark}</span> {k.text}</label>
        ))}
      </div>
      {scope === "held" && held.size === 0 && <p className="sub">保有銘柄がありません。「ポートフォリオ」のタブで保有証券のCSVを読み込むと、ここに出ます。</p>}
      {runs.length === 0 && <p className="empty">まだ通知がありません。次の更新で、前回との違いが記録されます。</p>}
      {runs.map((r) => (
        <section key={r.at} className="notice-run">
          <h3>{updatedAt(r.at.slice(0, 10), r.at)} の更新{r.prev_at ? <span className="sub">(前回: {updatedAt(r.prev_at.slice(0, 10), r.prev_at)})</span> : null}</h3>
          {r.shown.length === 0 ? <p className="sub">該当する変化は、ありません。</p> : (
            <ul className="notice-list">
              {r.shown.map((e, i) => (
                <li key={e.code + e.kind + i} className={`nt-${e.kind}`}>
                  {kindTag(e)}
                  <button type="button" className="nt-name" onClick={() => onOpen(e.code)}>{e.code} {e.name}</button>
                  {watch.has(e.code) && <span className="nt-mine" title="ウォッチ銘柄">★</span>}{held.has(e.code) && <HeldBadge />}
                  <span className="nt-text">{e.kind === "buy" || e.kind === "label" ? <LabelChange e={e} /> : e.kind === "risk" ? <RiskChange e={e} /> : describe(e)}</span>
                  {e.why && e.why.length > 0 && <span className="nt-why" title="前回の更新との、数字の違い">理由: {e.why.join(" / ")}</span>}
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
      <DisclosureList data={disclosures} scope={filter} mine={mine} watch={watch} held={held} onOpen={onOpen} />
      <LiveCheckTable live={live} />
    </div>
  );
}

/** 配当の発表の、タグの色。増配・復配は緑の枠、減配・無配は赤の枠、方針は青、そのほかは目立たせない */
const DISC_CLS: Record<DisclosureKind, string> = { up: "nt-k-up", down: "nt-k-down", policy: "nt-k-target", revise: "nt-k-neutral", decide: "nt-k-neutral", other: "nt-k-neutral" };
const DISC_MARK: Record<DisclosureKind, string> = { up: "▲", down: "▼", policy: "", revise: "", decide: "", other: "" };
const DISC_MAX = 60;

/** 配当の発表(適時開示)。東証の開示のうち、配当に関する件名を、このアプリにある銘柄だけ、新しい順に出す。上の範囲の切り替えに従う */
function DisclosureList({ data, scope, mine, watch, held, onOpen }: { data: DisclosureData | null; scope: "mine" | "all"; mine: Set<string>; watch: Set<string>; held: ReadonlySet<string>; onOpen: (code: string) => void }) {
  const all = data ? filterDisclosures(data.items, scope, mine) : [];
  const shown = all.slice(0, DISC_MAX);
  return (
    <section className="notice-run">
      <h3>配当の発表(適時開示)<span className="sub">{data ? `直近60日の、配当に関する開示 ${all.length}件` : ""}</span></h3>
      <p className="sub">東証の適時開示(TDnet)のうち、配当の増額・減額・予想の修正・配当の決定・還元方針に関する件名を、更新のたびに拾います。件名だけを使い、中身(金額)は、リンク先の開示で確かめてください。</p>
      {!data ? <p className="sub">まだ取得できていません(次の更新から表示します)。</p> : shown.length === 0 ? <p className="sub">該当する開示は、ありません。</p> : (
        <ul className="notice-list">
          {shown.map((x) => (
            <li key={x.id} className={`nt-${x.kind}`}>
              <span className={`nt-kind ${DISC_CLS[x.kind]}`}>{DISC_MARK[x.kind] && <b aria-hidden="true">{DISC_MARK[x.kind]} </b>}{DISCLOSURE_TEXT[x.kind]}</span>
              <button type="button" className="nt-name" onClick={() => onOpen(x.code)}>{x.code} {x.name}</button>
              {watch.has(x.code) && <span className="nt-mine" title="ウォッチ銘柄">★</span>}{held.has(x.code) && <HeldBadge />}
              <span className="nt-text">{x.url ? <a href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a> : x.title}<span className="sub"> ({x.t})</span></span>
            </li>
          ))}
        </ul>
      )}
      {all.length > shown.length && <p className="sub">新しい順に、{DISC_MAX}件まで表示しています(全{all.length}件)。</p>}
    </section>
  );
}

const DEFAULT_GROUP = "qb";    // 初めは「候補以上」(厳選+候補)。アプリの狙いは、ここが全体より良いか

/** ライブ検証(月別・30日ごと)。判定が、実際の、その後の値動き・減配と、結びついたか。過去のデータで試すバックテストには限界があるので、毎日の記録から、時間をかけて測る */
function LiveCheckTable({ live }: { live: LiveCheck | null }) {
  const [metric, setMetric] = useState<LiveMetricKey>("ret");
  const [group, setGroup] = useState(DEFAULT_GROUP);
  const info = LIVE_METRICS.find((m) => m.key === metric)!;
  const months = live?.months.filter((m) => m.cells[group]?.some(Boolean)) ?? [];
  const steps = live?.steps ?? 12;
  return (
    <section className="notice-run live">
      <h3>判定のその後(ライブ検証)</h3>
      <p className="sub">
        毎日(取引日ごとに)、全銘柄の判定・総合点・各指標・チェックを記録し(3年分)、30日ごとに、その後の値動きと減配を、判定の区分ごとに集計しています。
        {live?.first ? `記録は ${live.first} から ${live.last} まで、${live.days}日分。` : "記録は、これから始まります(次の更新から)。"}
        行は、記録した月です(その月の各日の平均)。毎日の記録は、ほぼ同じ銘柄が重なるので、件数を積み上げて差が確かに見えるようにはせず、日ごとの平均を、月ごとに平均しています。
        観察の期間が短いうちは、差が偶然かどうかは、言えません。バックテストには、上場廃止の銘柄が入っていない・取れる決算が短いなどの限界があるため、こちらの実測で確かめていきます。
      </p>
      {live && (
        <>
          <div className="toolbar">
            <div className="layout-toggle" role="group" aria-label="見る値">
              {LIVE_METRICS.map((m) => (
                <button key={m.key} type="button" className={metric === m.key ? "on" : ""} aria-pressed={metric === m.key} title={m.note}
                  onClick={() => setMetric(m.key)}>{m.label}</button>
              ))}
            </div>
            <label>判定の区分
              <select value={group} onChange={(e) => setGroup(e.target.value)}>
                {live.groups.map((g) => <option key={g.key} value={g.key}>{g.name}</option>)}
              </select>
            </label>
          </div>
          <p className="sub">{info.note}。</p>
          {months.length === 0 ? <p className="sub">まだ、30日たった記録がありません。</p> : (
            <div className="table-wrap">
              <table className="live-tbl">
                <thead>
                  <tr><th>記録した月</th>{Array.from({ length: steps }, (_, k) => <th key={k}>{live.step * (k + 1)}日後</th>)}</tr>
                </thead>
                <tbody>
                  {months.map((m) => (
                    <tr key={m.m}>
                      <th>{m.m}<span className="sub"> ({m.days}日)</span></th>
                      {Array.from({ length: steps }, (_, k) => {
                        const c = m.cells[group]?.[k];
                        const tone = liveTone(c, metric);
                        return (
                          <td key={k} className={tone == null ? "" : tone ? "lv-good" : "lv-bad"}
                            title={c ? `${c[0]}日分の平均(のべ ${c[1]}件)` : undefined}>{liveValue(c, metric)}</td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}
