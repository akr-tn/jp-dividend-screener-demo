import { useMemo } from "react";
import type { ReitDataset } from "../../types";
import { defaultEtfDir, filterEtfs, sortEtfs, type EtfPrefs, type EtfSortKey } from "../../lib/etf";
import ReitTable from "./ReitTable";

interface Props {
  reits: ReitDataset | null;
  error: string | null;
  prefs: EtfPrefs;
  onPrefs: (p: EtfPrefs) => void;
  onOpen: (code: string) => void;
}

/** J-REIT(不動産投資信託)の一覧。株とは別のデータで、決算の指標(PER・ROE・配当性向)ではなく、分配金・利回りの推移で見る */
export default function ReitList({ reits, error, prefs, onPrefs, onOpen }: Props) {
  const rows = useMemo(() => (reits ? sortEtfs(filterEtfs(reits.reits, prefs), prefs.sortKey, prefs.sortDir) : []), [reits, prefs]);
  if (error) return <p className="empty">{error}</p>;
  if (!reits) return <p className="empty">読み込み中…</p>;
  const set = <K extends keyof EtfPrefs>(k: K, v: EtfPrefs[K]) => onPrefs({ ...prefs, [k]: v });
  const onSort = (k: EtfSortKey) =>
    k === prefs.sortKey ? set("sortDir", prefs.sortDir === 1 ? -1 : 1) : onPrefs({ ...prefs, sortKey: k, sortDir: defaultEtfDir(k) });
  const group = reits.groups.find((g) => g.name === prefs.group);
  return (
    <>
      {reits.sample && !reits.mock && (
        <p className="etf-sample">⚠ このJ-REITのデータは合成サンプルです(実在の投資法人の実績ではありません)。実データは、更新ジョブ(GitHub Actions)で取得すると入ります。</p>
      )}
      <div className="toolbar">
        <input type="search" placeholder="コード・名称で検索" value={prefs.query} onChange={(e) => set("query", e.target.value)} />
        <label>グループ <select value={prefs.group} onChange={(e) => set("group", e.target.value)}>
          <option value="">すべて</option>{reits.groups.map((g) => <option key={g.name}>{g.name}</option>)}
        </select></label>
        <label>最低利回り <input type="number" step="0.5" min="0" value={prefs.minYield}
          onChange={(e) => set("minYield", Number(e.target.value) || 0)} />%</label>
        <label><input type="checkbox" checked={prefs.onlyZone} onChange={(e) => set("onlyZone", e.target.checked)} /> 買い時・要確認のみ</label>
        <span className="list-count">{rows.length === reits.reits.length ? `${rows.length}本` : `${rows.length} / ${reits.reits.length}本`}</span>
      </div>
      {group && <p className="sub tab-note"><b>{group.name}</b>: {group.note}</p>}
      <p className="sub scroll-hint">← 横にスクロールすると、続きの列が見えます。銘柄を押すと、詳細を開きます。</p>
      <ReitTable rows={rows} sortKey={prefs.sortKey} sortDir={prefs.sortDir} onSort={onSort} onOpen={onOpen} />
      <details className="q-note">
        <summary>この表の見方・注意</summary>
        <p className="sub tab-note">
          J-REITは、株とは別のデータです。決算の指標(PER・ROE・配当性向など)ではなく、分配金と利回りの推移で見るので、総合スコアや優良の判定は付けていません。
          利回りは、直近12か月の分配金の合計 ÷ 投資口価格(税引前)です。J-REITは、利益のほぼ全部を分配する仕組みで、分配金は、賃料収入のほか、物件の売却益や、増資・借入の状況でも変わります。
          「目安」は、そのREITの過去10年の月末利回りの上位20%ラインで、現在の利回りがこれ以上なら緑で表示します(割安とは限りません)。
          PBRは、帳簿価額ベースの純資産で割ったもので、REITの「NAV倍率」(不動産の時価ベース)とは別です。1343は、東証REIT指数に連動するETFで、PBRや時価総額(純資産で代用)の意味が、REITとは少し違います。
          並べ替えは、見出しを押します。
        </p>
      </details>
    </>
  );
}
