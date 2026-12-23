import { useMemo } from "react";
import { useDataset } from "./hooks/useDataset";
import { useEtfPrefs } from "./hooks/useEtfPrefs";
import { isUsStock, US_STOCK_PREFS_KEY } from "./lib/etf";
import { useEtfs } from "./hooks/useEtfs";
import { useReits } from "./hooks/useReits";
import { useFavorites } from "./hooks/useFavorites";
import { useHashRoute } from "./hooks/useHashRoute";
import { useListPrefs } from "./hooks/useListPrefs";
import { useMyHoldings } from "./hooks/useMyHoldings";
import { useChanges } from "./hooks/useChanges";
import { useLiveCheck } from "./hooks/useLiveCheck";
import { useDisclosures } from "./hooks/useDisclosures";
import { REIT_PREFS_KEY } from "./lib/etf";
import { updatedAt } from "./lib/format";
import { latestPriceDate } from "./lib/stocks";
import { heldCodes } from "./lib/holdings";
import StockList from "./features/list/StockList";
import StockDetail from "./features/detail/StockDetail";
import EtfDetail from "./features/etf/EtfDetail";
import ReitDetail from "./features/reit/ReitDetail";

/** ETFの詳細は、URLのハッシュを #etf:VYM の形にする(株の詳細は #8058)。株のコードとは、重ならない */
const ETF_ROUTE = "etf:";
/** J-REITの詳細は #reit:8951 の形(株の詳細は #8058、ETFは #etf:VYM) */
const REIT_ROUTE = "reit:";

/** 一覧のデータ(stocks.json)を読み込んでいる間の表示。表の形の場所取りを出して、固まっていないことが分かるようにする */
function Loading({ error }: { error: string | null }) {
  if (error) return <p className="hold-error" role="alert">{error}。<button type="button" className="retry" onClick={() => location.reload()}>再読み込み</button></p>;
  return (
    <div className="loading" role="status" aria-live="polite">
      <p className="loading-msg">データを読み込み中…(初回は、数秒かかることがあります)</p>
      <div className="skel-list" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <div key={i} className="skel-row" />)}</div>
    </div>
  );
}

export default function App() {
  const { data, error } = useDataset();
  const [code, go] = useHashRoute();
  const [favs, toggleFav] = useFavorites();
  const [holdings, setHoldings] = useMyHoldings();   // 自分の保有銘柄(ポートフォリオのタブと、一覧の「保有」の印・絞り込みで共有)
  const held = useMemo(() => heldCodes(holdings?.holdings), [holdings]);
  const { changes, changesLoaded } = useChanges(true);   // 前回の更新からの変化(小さいファイル。「通知」タブの件数にも使う)
  const [prefs, setPrefs] = useListPrefs();   // 一覧の絞り込み・並び順。詳細から戻っても残す
  const live = useLiveCheck(prefs.view === "notice");   // ライブ検証の集計。通知のタブを開くまで読み込まない
  const disclosures = useDisclosures(prefs.view === "notice" || prefs.view === "watch" || prefs.view === "all" || prefs.view === "test");   // 配当の発表(適時開示)。通知のタブと、減配の印を出す一覧で読む
  const [etfPrefs, setEtfPrefs] = useEtfPrefs();
  const [usPrefs, setUsPrefs] = useEtfPrefs(US_STOCK_PREFS_KEY);   // 米国株の一覧(ETFと別に保存)
  const [reitPrefs, setReitPrefs] = useEtfPrefs(REIT_PREFS_KEY);   // J-REITの一覧の絞り込み・並び順(ETFと同じ形で、別に保存)
  const etfSymbol = code.startsWith(ETF_ROUTE) ? code.slice(ETF_ROUTE.length) : null;   // #etf:VYM はETFの詳細
  const { etfs, etfError } = useEtfs(prefs.view === "etf" || prefs.view === "ustock" || prefs.view === "portfolio" || etfSymbol !== null);   // ETFのタブ・詳細、またはETFのポートフォリオを開くまで、読み込まない
  const reitCode = code.startsWith(REIT_ROUTE) ? code.slice(REIT_ROUTE.length) : null;   // #reit:8951 はJ-REITの詳細
  const { reits, reitError } = useReits(prefs.view === "reit" || prefs.view === "portfolio" || reitCode !== null);   // J-REITのタブ・詳細、または保有(ポートフォリオ)を開くまで、読み込まない
  const stock = etfSymbol === null && reitCode === null ? data?.stocks.find((s) => s.code === code) : undefined;
  const usDetail = etfSymbol !== null && etfs?.etfs.some((e) => e.symbol === etfSymbol && isUsStock(e));   // 通貨の選択は、開いた銘柄の側のタブと共通
  const priceDate = data ? latestPriceDate(data.stocks) : null;

  return (
    <div className={"page " + (stock || etfSymbol !== null || reitCode !== null ? "detail" : "list")}>
      <header>
        <h1>JP Dividend Screener (Demo)</h1>
        <span id="meta">
          {error ?? (data ? `更新: ${updatedAt(data.generated, data.generated_at)} / 株価: ${priceDate ?? "-"} 時点 / ${data.stocks.length}銘柄` : "読み込み中…")}
        </span>
      </header>
      {data?.mock && (
        <div id="banner">
          ⚠ 動作確認用のモックデータ(合成サンプル)を表示中です。実在企業の実績ではありません。実データに戻すには、screening.json の use_mock を false にします。
        </div>
      )}
      {data?.sample && !data.mock && (
        <div id="banner">
          ⚠ これは合成サンプルデータです(実在企業の実績ではありません)。実データは GitHub Actions の取得ジョブで生成されます。
        </div>
      )}
      <main>
        {reitCode !== null
          ? <ReitDetail reits={reits} error={reitError} code={reitCode} onBack={() => go("")} />
          : etfSymbol !== null
          ? <EtfDetail etfs={etfs} error={etfError} symbol={etfSymbol} ccy={(usDetail ? usPrefs : etfPrefs).ccy} onCcy={(c) => (usDetail ? setUsPrefs({ ...usPrefs, ccy: c }) : setEtfPrefs({ ...etfPrefs, ccy: c }))} onBack={() => go("")} />
          : !data ? <Loading error={error} />
          : (stock
            ? <StockDetail stock={stock} onBack={() => go("")} />
            : <StockList stocks={data.stocks} criteria={data.quality_criteria} priceDate={priceDate} prefs={prefs} onPrefs={setPrefs} favs={favs} onToggleFav={toggleFav} held={held} changes={changes} changesLoaded={changesLoaded} disclosures={disclosures} live={live} holdings={holdings} onHoldings={setHoldings} onOpen={go}
                etfs={etfs} etfError={etfError} etfPrefs={etfPrefs} onEtfPrefs={setEtfPrefs} usPrefs={usPrefs} onUsPrefs={setUsPrefs} onOpenEtf={(sym) => go(ETF_ROUTE + sym)}
                reits={reits} reitError={reitError} reitPrefs={reitPrefs} onReitPrefs={setReitPrefs} onOpenReit={(c) => go(REIT_ROUTE + c)} />)}
      </main>
      <footer>
        データは Yahoo Finance(yfinance)由来で、遅延・誤りを含む場合があります。配当方針は手動管理です。総合スコアは機械的な目安で、過去の検証でも、割安度の指標が、その後の値上がりを示したわけではありません。このサイトは、個人の学習・研究のために作ったもので、投資の助言や勧誘ではありません。数字は参考のために出していて、売買の判断は、ご自身の責任で、会社の開示資料や証券会社の情報を確認したうえで行ってください。
      </footer>
    </div>
  );
}
