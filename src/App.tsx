import { useDataset } from "./hooks/useDataset";
import { useFavorites } from "./hooks/useFavorites";
import { useHashRoute } from "./hooks/useHashRoute";
import { latestPriceDate } from "./lib/stocks";
import StockList from "./features/list/StockList";
import StockDetail from "./features/detail/StockDetail";

export default function App() {
  const { data, error } = useDataset();
  const [code, go] = useHashRoute();
  const [favs, toggleFav] = useFavorites();
  const stock = data?.stocks.find((s) => s.code === code);
  const priceDate = data ? latestPriceDate(data.stocks) : null;

  return (
    <>
      <header>
        <h1>JP Dividend Screener (Demo)</h1>
        <span id="meta">
          {error ?? (data ? `更新: ${data.generated} / 株価: ${priceDate ?? "-"} 時点 / ${data.stocks.length}銘柄` : "読み込み中…")}
        </span>
      </header>
      {data?.limit != null && (
        <div id="banner">
          ⚠ 試験表示: 動作確認のため、取得する銘柄を{data.limit}銘柄に絞っています(通常の表示ではありません)。全銘柄に戻すには、screening.json の fetch_limit を null にします。
        </div>
      )}
      {data?.sample && (
        <div id="banner">
          ⚠ これは合成サンプルデータです(実在企業の実績ではありません)。実データは GitHub Actions の取得ジョブで生成されます。
        </div>
      )}
      <main>
        {data && (stock
          ? <StockDetail stock={stock} onBack={() => go("")} />
          : <StockList stocks={data.stocks} criteria={data.quality_criteria} priceDate={priceDate} favs={favs} onToggleFav={toggleFav} onOpen={go} />)}
      </main>
      <footer>
        データは Yahoo Finance(yfinance)由来で、遅延・誤りを含む場合があります。配当方針は手動管理です。買い時スコアは機械的な目安であり投資助言ではありません。投資は自己責任で。
      </footer>
    </>
  );
}
