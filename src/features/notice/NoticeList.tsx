import { useMemo, useState } from "react";
import type { Stock } from "../../types";
import { filterEvents, type NoticeData, type NoticeEvent, type NoticeKind } from "../../lib/notice";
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
  stocks: Stock[];
  mine: Set<string>;        // ウォッチ・保有・お気に入りの銘柄コード
  onOpen: (code: string) => void;
}

/** 通知: 前回の更新からの変化(アプリ内だけ。外部への通知はしない)。直近の更新ごとにまとめ、初期は、自分の銘柄(ウォッチ・保有・お気に入り)だけ */
export default function NoticeList({ changes, loaded, mine, onOpen }: Props) {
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
    </div>
  );
}
