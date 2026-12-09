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
