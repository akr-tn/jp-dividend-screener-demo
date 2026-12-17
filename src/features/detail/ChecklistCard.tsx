import type { Stock } from "../../types";
import { passCount } from "../../lib/watch";

const GROUPS: { title: string; from: number; to: number }[] = [
  { title: "株価・配当", from: 0, to: 4 },
  { title: "収益性・成長性", from: 4, to: 7 },
  { title: "財務健全性", from: 7, to: 10 },
];
const mark = (ok: boolean | null) => (ok === true ? "○" : ok === false ? "×" : "-");

/** 分析用チェックリスト(10項目)。総合スコア・優良とは別の基準で、採点には使わない。 */
export default function ChecklistCard({ stock: s }: { stock: Stock }) {
  const items = s.checklist;
  if (!items || items.length === 0) return null;
  const known = items.filter((c) => c.ok !== null).length;
  return (
    <div className="card">
      <h3>チェックリスト(10項目) <span className="sub">判定できた{known}項目のうち、{passCount(s)}項目を満たす</span></h3>
      {GROUPS.map((g) => (
        <div key={g.title} className="chk-grp">
          <div className="chk-grp-t">{g.title}</div>
          <ul className="chk-list">
            {items.slice(g.from, g.to).map((c) => (
              <li key={c.n} className={c.ok === true ? "ok" : c.ok === false ? "ng" : "na"} title={c.note || undefined}>
                <span className="mk">{mark(c.ok)}</span>
                <span className="lb">{c.label}</span>
                <span className="vl">{c.value}{c.note ? ` (${c.note})` : ""}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <div className="sub" style={{ marginTop: 6 }}>
        利回りは税引前。○=満たす、×=満たさない、-=判定できない(データなし・金融業は対象外・配当方針のメモなし)。
        判定点や「優良」とは別の基準で、判定の採点には使っていません(過去の検証もしていません)。総合点(参考)の計算にだけ(判定点 × 70% + チェックの達成率 × 30%。表示用の仮の点)、入れています。
      </div>
    </div>
  );
}
