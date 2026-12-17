import { useMemo, useState } from "react";
import type { Stock } from "../../types";
import { filterEvents, type LiveCheck, type NoticeData, type NoticeEvent, type NoticeKind } from "../../lib/notice";
import { labelText } from "../../lib/wording";
import { updatedAt } from "../../lib/format";

const KINDS: { key: NoticeKind; text: string; title: string }[] = [
  { key: "buy", text: "候補に到達", title: "総合判定が、候補(スコア70以上で、重要な条件を満たす)になった" },
  { key: "target", text: "目安利回りに到達", title: "株価が下がるなどして、利回りが、目安利回り(買い時の利回り)以上になった" },
  { key: "warning", text: "新しい警告", title: "前の更新にはなかった警告(減配・赤字・配当性向・営業CF・FCFなど)が付いた" },
  { key: "label", text: "判定の変化", title: "総合判定(注目・様子見・見送りなど)が変わった" },
];

function describe(e: NoticeEvent): string {
  if (e.kind === "buy") return `${labelText(e.from!)} → ${labelText(e.to!)}`;
  if (e.kind === "label") return `${e.up ? "↑" : "↓"} ${labelText(e.from!)} → ${labelText(e.to!)}`;
  if (e.kind === "target") return `利回り ${e.yield?.toFixed(2) ?? "-"}% が、目安利回り ${e.buy_yield?.toFixed(2) ?? "-"}% に到達`;
  return (e.warnings ?? []).join(" / ");
}

interface Props {
  changes: NoticeData | null;
  loaded: boolean;
  live: LiveCheck | null;
  stocks: Stock[];
  mine: Set<string>;        // ウォッチ・保有・お気に入りの銘柄コード
  onOpen: (code: string) => void;
}

/** 通知: 前回の更新からの変化(アプリ内だけ。外部への通知はしない)。直近の更新ごとにまとめ、初期は、自分の銘柄(ウォッチ・保有・お気に入り)だけ */
export default function NoticeList({ changes, loaded, live, mine, onOpen }: Props) {
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const [kinds, setKinds] = useState<Set<NoticeKind>>(new Set(KINDS.map((k) => k.key)));
  const runs = useMemo(() => (changes?.runs ?? []).map((r) => ({ ...r, shown: filterEvents(r.events, scope, mine, kinds) })), [changes, scope, mine, kinds]);
  if (!loaded) return <p className="empty">読み込み中…</p>;
  const toggle = (k: NoticeKind) => setKinds((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n; });
  return (
    <div className="notice">
      <p className="sub">更新のたびに、前回の更新との違いを記録します(直近10回分)。アプリの中で見るだけで、メールなどへの通知はしません。</p>
      <div className="toolbar">
        <div className="layout-toggle" role="group" aria-label="通知の範囲">
          <button type="button" className={scope === "mine" ? "on" : ""} aria-pressed={scope === "mine"} onClick={() => setScope("mine")}
            title="ウォッチ・保有・お気に入りの銘柄だけ">自分の銘柄({mine.size})</button>
          <button type="button" className={scope === "all" ? "on" : ""} aria-pressed={scope === "all"} onClick={() => setScope("all")}>すべての銘柄</button>
        </div>
        {KINDS.map((k) => (
          <label key={k.key} title={k.title}><input type="checkbox" checked={kinds.has(k.key)} onChange={() => toggle(k.key)} /> {k.text}</label>
        ))}
      </div>
      {runs.length === 0 && <p className="empty">まだ通知がありません。次の更新で、前回との違いが記録されます。</p>}
      {runs.map((r) => (
        <section key={r.at} className="notice-run">
          <h3>{updatedAt(r.at.slice(0, 10), r.at)} の更新{r.prev_at ? <span className="sub">(前回: {updatedAt(r.prev_at.slice(0, 10), r.prev_at)})</span> : null}</h3>
          {r.shown.length === 0 ? <p className="sub">該当する変化は、ありません。</p> : (
            <ul className="notice-list">
              {r.shown.map((e, i) => (
                <li key={e.code + e.kind + i} className={`nt-${e.kind}${e.kind === "warning" || (e.kind === "label" && !e.up) ? " nt-bad" : ""}`}>
                  <span className="nt-kind">{KINDS.find((k) => k.key === e.kind)!.text}</span>
                  <button type="button" className="nt-name" onClick={() => onOpen(e.code)}>{e.code} {e.name}</button>
                  {mine.has(e.code) && <span className="nt-mine" title="ウォッチ・保有・お気に入りの銘柄">★</span>}
                  <span className="nt-text">{describe(e)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
      <LiveCheckTable live={live} />
    </div>
  );
}

const GROUPS = ["厳選", "候補", "注目", "様子見", "見送り"];
const pct = (v: number | undefined) => (v == null ? "-" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);

/** ライブ検証: 判定が、実際の、その後の値動きと、結びついたか。過去のデータで試すバックテストには限界があるので、実際の更新の記録から、時間をかけて測る */
function LiveCheckTable({ live }: { live: LiveCheck | null }) {
  return (
    <section className="notice-run live">
      <h3>判定のその後(ライブ検証)</h3>
      <p className="sub">
        週に1回、全銘柄の判定と株価を記録し、30・90・180日たったあとの株価の変化を、判定ごとに集計しています(配当は入れていません)。
        {live?.first ? `記録は ${live.first} から、${live.snapshots}回分。` : "記録は、これから始まります(次の更新から)。"}
        観察の期間が短いうちは、件数が少なく、差が偶然かどうかは、言えません。過去のデータで試した結果(バックテスト)は、上場廃止の銘柄が入っていない・取れる決算が短いなどの限界があるため、こちらの実測で確かめていきます。
      </p>
      {live && live.horizons.some((h) => h.snapshot) && (
        <div className="table-wrap">
          <table className="live-tbl">
            <thead><tr><th>期間</th>{GROUPS.map((g) => <th key={g}>{g}</th>)}<th title="候補以上(厳選・候補)の平均 − それ以外の平均">候補以上の差</th></tr></thead>
            <tbody>
              {live.horizons.map((h) => (
                <tr key={h.days}>
                  <th>{h.days}日後{h.snapshot ? <span className="sub"> ({h.snapshot} の記録)</span> : null}</th>
                  {h.snapshot ? GROUPS.map((g) => {
                    const x = h.groups?.[g];
                    return <td key={g} title={x?.n ? `中央値 ${pct(x.median)} / 上がった割合 ${x.pos}%` : undefined}>{x?.n ? <>{pct(x.mean)}<span className="sub"> ({x.n})</span></> : "-"}</td>;
                  }) : <td colSpan={GROUPS.length} className="sub">まだ、{h.days}日たった記録がありません</td>}
                  <td>{h.snapshot && h.buy_gap != null ? `${h.buy_gap > 0 ? "+" : ""}${h.buy_gap.toFixed(1)}pt` : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
