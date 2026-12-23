import CutAlertBadge from "./CutAlertBadge";
import type { CutAlert } from "../../lib/cutAlert";
import { useMemo, useRef } from "react";
import { useDragScroll } from "../../hooks/useDragScroll";
import { useStickyHeader } from "../../hooks/useStickyHeader";
import type { ChecklistItem, Stock } from "../../types";
import { HeldBadge } from "./columns";
import { specialNote } from "../../lib/wording";
import { fmt } from "../../lib/format";
import { yieldFor, type DivBasis } from "../../lib/dividend";
import { groupScore, yieldInZone } from "../../lib/stocks";
import TierBadge, { cappedFrom } from "./TierBadge";
import { finalScore } from "../../lib/finalScore";
import { defaultWatchDir, passCount, sortWatch, type WatchSort, type WatchSortKey } from "../../lib/watch";

/** ウォッチ銘柄の分析用チェックリスト(10項目)。判定点とは別の基準で、判定の採点には使わない(総合点(参考)の表示にだけ、30%で入れる)。 */
const GROUPS: { title: string; span: number }[] = [
  { title: "株価・配当(4)", span: 4 },
  { title: "収益性・成長性(3)", span: 3 },
  { title: "財務健全性(3)", span: 3 },
];
const HEADS = ["利回り\n3.75%以上", "PBR\n0.5〜1.5倍", "配当方針・\n減配なし", "配当の\n継続力", "売上高\n上昇", "営業利益率\n10%以上", "EPS・BPS\n上昇", "自己資本比率\n50%以上", "流動比率\n200%以上", "現金等の割合\n高く上昇"];

/** 「すべて」タブと同じ、参考の指標(総合スコアとは別に、チェックリストの隣で見られるようにする) */
const REF: { key: "value" | "stability" | "growth"; label: string; title: string }[] = [
  { key: "value", label: "割安度", title: "割安度(0〜100)。利回りの水準・過去との比較・PER・PBR・株価位置・タイミング" },
  { key: "stability", label: "安定性", title: "安定性(0〜100)。非減配・配当性向・黒字・有利子負債・自己資本比率・フリーCF・株価の変動" },
  { key: "growth", label: "成長性", title: "成長性(0〜100)。配当・売上・利益・EPSの成長、連続増配、ROE・営業利益率" },
];
/** 70以上は緑、50未満は赤(「すべて」タブと同じ) */
const scCls = (v: number | null) => (v == null ? "" : v >= 70 ? "sc-hi" : v < 50 ? "sc-lo" : "");

const mark = (c: ChecklistItem) => (c.ok === true ? "○" : c.ok === false ? "×" : "-");

interface Props {
  rows: Stock[];
  onOpen: (code: string) => void;
  /** 並び順。詳細画面から戻っても残すため、状態は親が持つ */
  sort: WatchSort;
  onSort: (s: WatchSort) => void;
  /** お気に入り(「すべて」タブと同じもの。どのタブで押しても共通) */
  favs: ReadonlySet<string>;
  onToggleFav: (code: string) => void;
  /** 保有している日本株のコード(名前の横に、「保有」の印を出す) */
  held: ReadonlySet<string>;
  /** 減配・無配の印(コード → 印) */
  alerts?: ReadonlyMap<string, CutAlert>;
  /** 配当の基準(実績/予想)。利回りの列の表示と、利回りの並び替えに使う */
  divBasis: DivBasis;
}

export default function ChecklistTable({ rows, onOpen, sort, onSort: setSort, favs, onToggleFav, held, alerts, divBasis }: Props) {
  const wrap = useDragScroll<HTMLDivElement>();
  const head = useRef<HTMLDivElement>(null);
  useStickyHeader(wrap, head);
  const sorted = useMemo(() => sortWatch(rows, sort.key, sort.dir, divBasis), [rows, sort, divBasis]);
  const onSort = (key: WatchSortKey) => setSort(sort.key === key ? { key, dir: sort.dir === 1 ? -1 : 1 } : { key, dir: defaultWatchDir(key) });
  const arrow = (key: WatchSortKey) => (sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : "");
  const hasData = rows.some((s) => s.checklist);
  return (
    <>
    <div className="sticky-head" ref={head} />   {/* 横にスクロールする表の、固定する見出し(useStickyHeader が、中身を作る) */}
    <div className="table-wrap" ref={wrap}>
      <table className="chk">
        <thead>
          <tr className="grp">
            <th colSpan={5}></th>
            {GROUPS.map((g) => <th key={g.title} colSpan={g.span} className="g">{g.title}</th>)}
            <th colSpan={5} className="g" title="「すべて」タブと同じ指標です。10項目のチェックとは別の、参考の数字です">参考(すべてタブと同じ)</th>
          </tr>
          <tr>
            <th className="fav-cell" title="お気に入り(☆を押すと登録。「すべて」タブと共通)">★</th>
            <th className="code-cell" onClick={() => onSort("code")} title="押すと、コード順に並びます(もう一度押すと、逆順)">コード{arrow("code")}</th>
            <th className="stock-cell" onClick={() => onSort("name")} title="押すと、銘柄名の五十音順に並びます(もう一度押すと、逆順)">銘柄{arrow("name")}</th>
            <th className="pass" onClick={() => onSort("pass")} title="○の数(判定できない項目は、数えません)。押すと、並びが逆になります">
              ○の数{arrow("pass")}
            </th>
            <th className="n guide" onClick={() => onSort("yield")} title="押すと、現在の利回りの高い順に並びます(もう一度押すと、逆順)。下段の「目安」は、過去10年の月末利回りの上位20%ラインで、「すべて」タブの目安利回りと同じです。現在の利回りが目安以上なら、緑で表示します">利回り{arrow("yield")}</th>
            {HEADS.map((h, i) => <th key={i} className="h">{h}</th>)}
            {REF.map((r, i) => <th key={r.key} className={`n ref${i === 0 ? " first" : ""}`} title={r.title}>{r.label}</th>)}
            <th className="n ref" onClick={() => onSort("total")} title="判定(候補・注目など)と、判定点(割安度・安定性・成長性から出した点。チェックは入っていません)。⚠は、スコアに上限がかかる警告があること。押すと、スコアの高い順に並びます(もう一度押すと、逆順)">判定{arrow("total")}</th>
            <th className="n final" onClick={() => onSort("final")} title="総合点(参考) = 判定点 × 70% + チェックの達成率 × 30%(0〜100)。表示用で、判定には使いません。70:30は仮の初期値です。押すと、高い順に並びます(もう一度押すと、逆順)">
              総合点(参考){arrow("final")}
            </th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((s) => {
            const n = passCount(s), known = (s.checklist ?? []).filter((c) => c.ok !== null).length;
            return (
              <tr key={s.code} onClick={() => onOpen(s.code)}>
                <td className="fav-cell" onClick={(e) => { e.stopPropagation(); onToggleFav(s.code); }}>
                  <button type="button" className={"star-btn" + (favs.has(s.code) ? " on" : "")} aria-pressed={favs.has(s.code)}
                    aria-label={favs.has(s.code) ? `${s.name}をお気に入りから外す` : `${s.name}をお気に入りに追加`}
                    onClick={(e) => { e.stopPropagation(); onToggleFav(s.code); }}>{favs.has(s.code) ? "★" : "☆"}</button>
                </td>
                <td className="code-cell">{s.code}</td>
                <td className="stock-cell"><span className="name-text">{s.name}</span><CutAlertBadge a={alerts?.get(s.code)} />{held.has(s.code) && <HeldBadge />}{s.sector && <span className="sub sector-line">{s.sector}</span>}</td>
                <td className="pass" title={s.checklist ? `判定できた項目 ${known}件のうち ${n}件を満たす` : undefined}>
                  {s.checklist ? <><b>{n}</b><span className="sub"> / 10</span></> : "-"}
                </td>
                {divBasis === "forecast" ? (
                  <td className={`n guide${yieldInZone(s, divBasis) ? " in-zone" : ""}`}>
                    <b title="会社の予想の年間配当 ÷ 株価">{fmt(yieldFor(s, "forecast"), 2, "%")}</b>
                    <div className="sub" title={(s.metrics.fwd_warn ? "予想が実績と大きく違います(株式分割などで、基準がずれている疑い)ので、緑にしません。" : "") + `過去10年の月末利回りの上位20%ライン。予想の利回りがこれ以上なら、緑で表示します(直近12か月の実績の利回りは ${fmt(s.metrics.yield, 2, "%")})`}>目安 {fmt(s.metrics.buy_yield, 2, "%")}{s.metrics.fwd_warn ? " ⚠" : ""}</div>
                  </td>
                ) : (
                  <td className={`n guide${yieldInZone(s, divBasis) ? " in-zone" : ""}`}>
                    <b title={specialNote(s.metrics) ?? undefined}>{fmt(s.metrics.yield, 2, "%")}{s.metrics.reg_dividend != null && <span className="sub" aria-label="特別配当などを除いた利回り"> 特除</span>}</b>
                    <div className="sub">目安 {fmt(s.metrics.buy_yield, 2, "%")}</div>
                  </td>
                )}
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
                {REF.map((r, i) => { const v = groupScore(s, r.key); return <td key={r.key} className={`n ref${i === 0 ? " first" : ""} ${scCls(v)}`}>{v == null ? "-" : v}</td>; })}
                <td className="n ref">
                  {s.signal.warnings.length > 0 && <span className="warn-mark" title={s.signal.warnings.join("\n")}>⚠</span>}
                  <TierBadge s={s} /> <b>{s.signal.score}</b>
                  {cappedFrom(s) != null && <div className="sub" title="上限を掛ける前の点(素点)">元{cappedFrom(s)}</div>}
                </td>
                <td className={`n final ${scCls(finalScore(s))}`}>{finalScore(s) ?? "-"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {rows.length === 0 && <p className="empty">該当する銘柄がありません</p>}
      {rows.length > 0 && !hasData && <p className="empty">チェックリストは、取得データの更新後に表示されます</p>}
      <p className="sub chk-note">利回りは税引前。10項目のうち、○=満たす、×=満たさない、-=判定できない(データなし・金融業は対象外・配当方針のメモなし)。総合スコアには使いません。</p>
    </div>
    </>
  );
}
