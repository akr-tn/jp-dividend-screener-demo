import { useMemo } from "react";
import type { EtfDataset } from "../../types";
import { defaultEtfDir, filterEtfs, isUsStock, makeMoney, sortEtfs, type Ccy, type EtfPrefs, type EtfSortKey } from "../../lib/etf";
import EtfTable from "./EtfTable";
import FxCard from "./FxCard";
import VixCard from "./VixCard";

interface Props {
  etfs: EtfDataset | null;
  /** true=米国の個別株の一覧、false=米国ETFの一覧 */
  stock: boolean;
  error: string | null;
  prefs: EtfPrefs;
  onPrefs: (p: EtfPrefs) => void;
  onOpen: (symbol: string) => void;
}

/** 米国ETF・米国株の一覧。日本株とは別のデータで、総合スコアや優良の判定はない */
export default function EtfList({ etfs, stock, error, prefs, onPrefs, onOpen }: Props) {
  const money = makeMoney(etfs, prefs.ccy);       // 為替が取れていなければ、円を選んでいてもドルで出る
  const all = useMemo(() => (etfs ? etfs.etfs.filter((e) => isUsStock(e) === stock) : []), [etfs, stock]);
  const groups = etfs ? etfs.groups.filter((g) => all.some((e) => e.group === g.name)) : [];
  const groupName = groups.some((g) => g.name === prefs.group) ? prefs.group : "";   // このタブにないグループ(分ける前に保存した選択)は、すべて
  const rows = useMemo(
    () => sortEtfs(filterEtfs(all, { ...prefs, group: groupName }, money.ccy, money.rate), prefs.sortKey, prefs.sortDir, money.ccy, money.rate),
    [all, prefs, groupName, money.ccy, money.rate],
  );
  const unit = stock ? "銘柄" : "本";
  if (error) return <p className="empty">{error}</p>;
  if (!etfs) return <p className="empty">読み込み中…</p>;
  const set = <K extends keyof EtfPrefs>(k: K, v: EtfPrefs[K]) => onPrefs({ ...prefs, [k]: v });
  const onSort = (k: EtfSortKey) =>
    k === prefs.sortKey ? set("sortDir", prefs.sortDir === 1 ? -1 : 1) : onPrefs({ ...prefs, sortKey: k, sortDir: defaultEtfDir(k) });
  const group = groups.find((g) => g.name === groupName);
  return (
    <>
      {etfs.sample && !etfs.mock && (
        <p className="etf-sample">⚠ このデータは合成サンプルです(実在の銘柄の実績ではありません)。実データは、更新ジョブ(GitHub Actions)で取得すると入ります。</p>
      )}
      <div className="toolbar">
        <input type="search" placeholder="ティッカー・名称で検索" value={prefs.query} onChange={(e) => set("query", e.target.value)} />
        <label>グループ <select value={groupName} onChange={(e) => set("group", e.target.value)}>
          <option value="">すべて</option>{groups.map((g) => <option key={g.name}>{g.name}</option>)}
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
        <span className="list-count">{rows.length === all.length ? `${rows.length}${unit}` : `${rows.length} / ${all.length}${unit}`}</span>
      </div>
      <FxCard fx={etfs.fx} />
      <VixCard vix={etfs.vix} />
      {money.ccy === "jpy" && etfs.fx && (
        <p className="sub tab-note">円表示: 株価・{stock ? "時価総額" : "純資産"}は、{etfs.fx.date}時点の1ドル={etfs.fx.rate.toFixed(2)}円で換算しています。リターンは、為替の変動(円高・円安)を含む円建ての実績です。利回り(%)は、ドルでも円でも同じ値です。</p>
      )}
      {group && <p className="sub tab-note"><b>{group.name}</b>: {group.note}</p>}
      <p className="sub scroll-hint">← 横にスクロールすると、続きの列が見えます。{stock ? "銘柄" : "ETF"}を押すと、詳細を開きます。</p>
      <EtfTable stock={stock} rows={rows} sortKey={prefs.sortKey} sortDir={prefs.sortDir} onSort={onSort} money={money} onOpen={onOpen} />
      <details className="q-note">
        <summary>この表の見方・注意</summary>
        <p className="sub tab-note">
          {stock
            ? "米国の個別株は、日本株とは別のデータです。日本株のような総合スコアや優良の判定は付けていません。PER・配当性向・時価総額は、Yahooの値です。"
            : "米国ETFは、株とは別のデータです。決算(PER・ROE・配当性向など)がないので、総合スコアや優良の判定は付けていません。"}
          利回りは、直近12か月の分配金の合計 ÷ 株価(ドル建て・税引前)です。分配金のうち、元本の払い戻し(カバードコールのETFに多い)を含む場合があります。
          「目安」は、その銘柄の過去10年の月末利回りの上位20%ラインで、現在の利回りがこれ以上なら緑で表示します(割安とは限りません)。
          リターンは、分配金を再投資したとして計算した過去の実績で、将来を保証しません。為替の変動は、ドル表示では含みません(「円」を選ぶと、円建てのリターンを出します)。米国の源泉税(通常10%)は、どちらも含みません。
          並べ替えは、見出しを押します。
        </p>
      </details>
    </>
  );
}
