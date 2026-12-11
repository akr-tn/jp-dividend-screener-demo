import { useMemo, useState } from "react";
import type { QualityCriteria } from "../../types";
import { buildGlossary, filterGlossary } from "./glossaryData";

/** 「指標の説明」タブ。画面に出てくる指標・判定・警告の意味と、見方の目安をまとめる(優良の基準は、データの値と同じ) */
export default function Glossary({ criteria }: { criteria: QualityCriteria }) {
  const [query, setQuery] = useState("");
  const all = useMemo(() => buildGlossary(criteria), [criteria]);
  const shown = useMemo(() => filterGlossary(all, query), [all, query]);
  const count = shown.reduce((n, s) => n + s.terms.length, 0);
  return (
    <div className="glossary">
      <div className="toolbar">
        <input type="search" placeholder="指標名で検索(例: PER、配当性向、目安)" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="指標を検索" />
        <span className="list-count">{count}項目</span>
      </div>
      {!query && (
        <nav className="gl-nav" aria-label="分類">
          {all.map((s) => <a key={s.id} href={`#gl-${s.id}`} onClick={(e) => { e.preventDefault(); document.getElementById(`gl-${s.id}`)?.scrollIntoView({ block: "start" }); }}>{s.title}</a>)}
        </nav>
      )}
      <p className="sub tab-note">
        数字の目安は、採点の初期値です(過去の検証でも、割安度の指標と、その後の値上がりに、はっきりした関係はありませんでした)。投資助言ではなく、見比べるための目安です。
      </p>
      {shown.length === 0 && <p className="empty">「{query}」に当てはまる指標はありません</p>}
      {shown.map((s) => (
        <section key={s.id} id={`gl-${s.id}`} className="gl-sec">
          <h3>{s.title}</h3>
          {s.lead && <p className="sub">{s.lead}</p>}
          <dl>
            {s.terms.map((t) => (
              <div key={t.id} id={`gl-t-${t.id}`} className="gl-term">
                <dt>{t.name}{t.where && <span className="gl-where">{t.where}</span>}</dt>
                <dd>
                  <p className="gl-sum">{t.summary}</p>
                  {t.body.map((b, i) => <p key={i} className="gl-body">{b}</p>)}
                  {t.source && (
                    <p className="gl-src">
                      <b>{t.id.startsWith("ref-") ? "出すには" : "元のデータ"}</b> {t.source}
                      {t.fields && t.fields.length > 0 && <span className="gl-fields" title="Yahoo(yfinance)での項目名">{t.fields.map((f) => <code key={f}>{f}</code>)}</span>}
                    </p>
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
    </div>
  );
}
