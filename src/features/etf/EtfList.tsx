import { useMemo } from "react";
import type { EtfDataset } from "../../types";
import { defaultEtfDir, filterEtfs, makeMoney, sortEtfs, type Ccy, type EtfPrefs, type EtfSortKey } from "../../lib/etf";
import EtfTable from "./EtfTable";
import FxCard from "./FxCard";
import VixCard from "./VixCard";

interface Props {
  etfs: EtfDataset | null;
  error: string | null;
  prefs: EtfPrefs;
  onPrefs: (p: EtfPrefs) => void;
  onOpen: (symbol: string) => void;
}

/** 米国ETFの一覧。株とは別のデータで、決算がないので、総合スコアや優良の判定はない */
export default function EtfList({ etfs, error, prefs, onPrefs, onOpen }: Props) {
  const money = makeMoney(etfs, prefs.ccy);       // 為替が取れていなければ、円を選んでいてもドルで出る
  const rows = useMemo(
    () => (etfs ? sortEtfs(filterEtfs(etfs.etfs, prefs, money.ccy, money.rate), prefs.sortKey, prefs.sortDir, money.ccy, money.rate) : []),
    [etfs, prefs, money.ccy, money.rate],
  );
  if (error) return <p className="empty">{error}</p>;
  if (!etfs) return <p className="empty">読み込み中…</p>;
  const set = <K extends keyof EtfPrefs>(k: K, v: EtfPrefs[K]) => onPrefs({ ...prefs, [k]: v });
  const onSort = (k: EtfSortKey) =>
    k === prefs.sortKey ? set("sortDir", prefs.sortDir === 1 ? -1 : 1) : onPrefs({ ...prefs, sortKey: k, sortDir: defaultEtfDir(k) });
  const group = etfs.groups.find((g) => g.name === prefs.group);
  return (
    <>
      {etfs.sample && !etfs.mock && (
        <p className="etf-sample">⚠ このETFのデータは合成サンプルです(実在のETFの実績ではありません)。実データは、更新ジョブ(GitHub Actions)で取得すると入ります。</p>
      )}
      <div className="toolbar">
        <input type="search" placeholder="ティッカー・名称で検索" value={prefs.query} onChange={(e) => set("query", e.target.value)} />
        <label>グループ <select value={prefs.group} onChange={(e) => set("group", e.target.value)}>
          <option value="">すべて</option>{etfs.groups.map((g) => <option key={g.name}>{g.name}</option>)}
        </select></label>
        <label>最低利回り <input type="number" step="0.5" min="0" value={prefs.minYield}
          onChange={(e) => set("minYield", Number(e.target.value) || 0)} />%</label>
        {etfs.fx && (
          <span className="ccy-switch" role="group" aria-label="金額の通貨">
            {(["usd", "jpy"] as Ccy[]).map((c) => (
              <button key={c} type="button" className={money.ccy === c ? "on" : ""} aria-pressed={money.ccy === c} onClick={() => set("ccy", c)}>
                {c === "usd" ? "ドル" : "円"}
              </button>
            ))}
          </span>
        )}
        <label><input type="checkbox" checked={prefs.onlyZone} onChange={(e) => set("onlyZone", e.target.checked)} /> 買い時・要確認のみ</label>
        <span className="list-count">{rows.length === etfs.etfs.length ? `${rows.length}本` : `${rows.length} / ${etfs.etfs.length}本`}</span>
      </div>
      <FxCard fx={etfs.fx} />
      <VixCard vix={etfs.vix} />
      {money.ccy === "jpy" && etfs.fx && (
        <p className="sub tab-note">円表示: 株価・純資産は、{etfs.fx.date}時点の1ドル={etfs.fx.rate.toFixed(2)}円で換算しています。リターンは、為替の変動(円高・円安)を含む円建ての実績です。利回り(%)は、ドルでも円でも同じ値です。</p>
      )}
      {group && <p className="sub tab-note"><b>{group.name}</b>: {group.note}</p>}
      <p className="sub scroll-hint">← 横にスクロールすると、続きの列が見えます。ETFを押すと、詳細を開きます。</p>
      <EtfTable rows={rows} sortKey={prefs.sortKey} sortDir={prefs.sortDir} onSort={onSort} money={money} onOpen={onOpen} />
      <details className="q-note">
        <summary>この表の見方・注意</summary>
        <p className="sub tab-note">
          米国ETFは、株とは別のデータです。決算(PER・ROE・配当性向など)がないので、総合スコアや優良の判定は付けていません。
          利回りは、直近12か月の分配金の合計 ÷ 株価(ドル建て・税引前)です。分配金のうち、元本の払い戻し(カバードコールのETFに多い)を含む場合があります。
          「目安」は、そのETFの過去10年の月末利回りの上位20%ラインで、現在の利回りがこれ以上なら緑で表示します(割安とは限りません)。
          リターンは、分配金を再投資したとして計算した過去の実績で、将来を保証しません。為替の変動は、ドル表示では含みません(「円」を選ぶと、円建てのリターンを出します)。米国の源泉税(通常10%)は、どちらも含みません。
          並べ替えは、見出しを押します。
        </p>
      </details>
    </>
  );
}
