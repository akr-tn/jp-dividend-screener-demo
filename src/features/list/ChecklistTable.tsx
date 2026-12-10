import { useMemo, useState } from "react";
import type { ChecklistItem, Stock } from "../../types";
import { fmt } from "../../lib/format";
import { inBuyZone } from "../../lib/stocks";
import { defaultWatchDir, passCount, sortWatch, type WatchSortDir, type WatchSortKey } from "../../lib/watch";

/** ウォッチ銘柄の分析用チェックリスト(10項目)。総合スコアとは別で、採点には使わない。 */
const GROUPS: { title: string; span: number }[] = [
  { title: "株価・配当(4)", span: 4 },
  { title: "収益性・成長性(3)", span: 3 },
  { title: "財務健全性(3)", span: 3 },
];
const HEADS = ["利回り\n3.75%以上", "PBR\n0.5〜1.5倍", "配当方針・\n減配なし", "配当の\n継続力", "売上高\n上昇", "営業利益率\n10%以上", "EPS・BPS\n上昇", "自己資本比率\n50%以上", "流動比率\n200%以上", "現金等の割合\n高く上昇"];

const mark = (c: ChecklistItem) => (c.ok === true ? "○" : c.ok === false ? "×" : "-");

interface Props {
  rows: Stock[];
  onOpen: (code: string) => void;
}

export default function ChecklistTable({ rows, onOpen }: Props) {
  const [sort, setSort] = useState<{ key: WatchSortKey; dir: WatchSortDir }>({ key: "pass", dir: -1 });   // 初めは、○の多い順
  const sorted = useMemo(() => sortWatch(rows, sort.key, sort.dir), [rows, sort]);
  const onSort = (key: WatchSortKey) => setSort((p) => (p.key === key ? { key, dir: p.dir === 1 ? -1 : 1 } : { key, dir: defaultWatchDir(key) }));
  const arrow = (key: WatchSortKey) => (sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : "");
  const hasData = rows.some((s) => s.checklist);
  return (
    <div className="table-wrap">
      <table className="chk">
        <thead>
          <tr className="grp">
            <th colSpan={4}></th>
            {GROUPS.map((g) => <th key={g.title} colSpan={g.span} className="g">{g.title}</th>)}
          </tr>
          <tr>
            <th className="code-cell" onClick={() => onSort("code")} title="押すと、コード順に並びます(もう一度押すと、逆順)">コード{arrow("code")}</th>
            <th className="stock-cell" onClick={() => onSort("name")} title="押すと、銘柄名の五十音順に並びます(もう一度押すと、逆順)">銘柄{arrow("name")}</th>
            <th className="pass" onClick={() => onSort("pass")} title="○の数(判定できない項目は、数えません)。押すと、並びが逆になります">
              ○の数{arrow("pass")}
            </th>
            <th className="n guide" onClick={() => onSort("yield")} title="押すと、現在の利回りの高い順に並びます(もう一度押すと、逆順)。下段の「目安」は、過去10年の月末利回りの上位25%ライン(第3四分位数)で、「すべて」タブの目安利回りと同じです。現在の利回りが目安以上なら、緑で表示します">利回り{arrow("yield")}</th>
            {HEADS.map((h, i) => i === 0
              ? <th key={i} className="h" onClick={() => onSort("yield")} title="押すと、現在の利回りの高い順に並びます(もう一度押すと、逆順)">{h}{arrow("yield")}</th>
              : <th key={i} className="h">{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {sorted.map((s) => {
            const n = passCount(s), known = (s.checklist ?? []).filter((c) => c.ok !== null).length;
            return (
              <tr key={s.code} onClick={() => onOpen(s.code)}>
                <td className="code-cell">{s.code}</td>
                <td className="stock-cell"><span className="name-text">{s.name}</span>{s.sector && <span className="sub sector-line">{s.sector}</span>}</td>
                <td className="pass" title={s.checklist ? `判定できた項目 ${known}件のうち ${n}件を満たす` : undefined}>
                  {s.checklist ? <><b>{n}</b><span className="sub"> / 10</span></> : "-"}
                </td>
                <td className={`n guide${inBuyZone(s) ? " in-zone" : ""}`}>
                  <b>{fmt(s.metrics.yield, 2, "%")}</b>
                  <div className="sub">目安 {fmt(s.metrics.buy_yield, 2, "%")}</div>
                </td>
                {Array.from({ length: 10 }, (_, i) => {
                  const c = s.checklist?.[i];
                  if (!c) return <td key={i} className="c na">-</td>;
                  const cls = c.ok === true ? "ok" : c.ok === false ? "ng" : "na";
                  return (
                    <td key={i} className={`c ${cls}`} title={`${c.label}\n${c.value}${c.note ? `\n${c.note}` : ""}`}>
                      <span className="mk">{mark(c)}</span><span className="v">{c.value}</span>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
      {rows.length === 0 && <p className="empty">該当する銘柄がありません</p>}
      {rows.length > 0 && !hasData && <p className="empty">チェックリストは、取得データの更新後に表示されます</p>}
      <p className="sub chk-note">利回りは税引前。10項目のうち、○=満たす、×=満たさない、-=判定できない(データなし・金融業は対象外・配当方針のメモなし)。総合スコアには使いません。</p>
    </div>
  );
}
