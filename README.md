# 高配当株マネージャー

> **ご注意**: このアプリはデモ用です。表示される数値や判定(買い時スコアなど)は、正確性・最新性を保証するものではなく、誤りを含む可能性があります。投資判断には使用せず、必ず企業の開示資料や証券会社の情報で確認してください。

配当利回り・利回り推移・連続増配・非減配年数・配当方針・業績指標・買い時スコアを一覧/詳細で確認する静的Webアプリ(React + TypeScript + Vite)。

- データ取得: `pipeline/`(`python -m pipeline.fetch`)(yfinance)→ `public/data/stocks.json`
- ホスティング: GitHub Pages(公開リポジトリの場合は無料枠で利用可能)。GitHub Actions が平日夕方に自動更新
- お気に入りはブラウザの localStorage に保存(サーバー不要)

## 使い方
1. `tickers.json` に銘柄コードと配当方針(手動メモ)を追加
2. リポジトリの Settings → Pages → Source を「GitHub Actions」に設定
3. ローカル確認: `pip install -r requirements.txt && python -m pipeline.fetch && npm ci && npm run dev`
   (ネット無しなら `python -m pipeline.sample` で合成サンプル)

## 買い時スコア(0〜100の目安)
5つの観点で採点します。取得できなかった指標は対象外にして、満点の合計で正規化します(欠損で不利になりません)。

| 観点 | 満点 | 見る指標 |
|---|---|---|
| 割安度 | 35 | 利回りの過去5年内の位置 / PER / PBR |
| 配当の安定性 | 30 | 非減配年数 / 配当性向 / 純利益の黒字継続 / 連続増配年数 |
| 成長性 | 15 | 配当の年平均成長率 / 売上成長 / 利益成長 |
| 収益性 | 10 | ROE / 営業利益率 |
| タイミング | 10 | 200日移動平均との乖離 / 52週レンジ内の位置 |

**警告**: 配当性向100%超、利回り8%超、直近の純利益が赤字、直近3年以内の減配のいずれかに当てはまると、スコアの上限を69点にします(=「買い時」にならない)。高利回りに見える減配リスク銘柄を避けるためです。

70以上=買い時、50以上=検討。PER・PBRは業種を問わない一律の基準なので、銀行・保険など業種特有の水準がある銘柄では目安として見てください。投資助言ではありません。閾値は `pipeline/scoring.py` で調整できます。

## 銘柄の選び方
- `tickers.json`: 常に表示するウォッチ銘柄(配当方針メモもここ)
- `screening.json`: 東証の国内株全体から、利回りが `min_yield`〜`max_yield`% の上位 `max_stocks` 銘柄を自動追加
  - 上場銘柄一覧は JPX の無料公開データ、利回りは yfinance の一括取得で概算(直近12ヶ月の配当/株価)
  - `max_yield` は特別配当による見かけ上の高利回りを除くための上限
  - スクリーニングに失敗した場合はウォッチ銘柄のみで更新

## 手動管理する情報
自動取得できず、人が書いて更新する情報は次のとおりです(`tickers.json`)。

- **配当方針(`policy`)**: 「累進配当」「配当性向40%を目安」など、企業の方針の文言。データ源に項目がないため、IR資料(決算説明資料・中期経営計画など)を見て記入します。未記入の銘柄は画面で「未登録」と表示されます。現在入っている文言は暫定のため、必ずIR資料で確認してください。
- **ウォッチ銘柄の一覧と日本語名(`code` / `name`)**: 条件に関係なく常に表示する銘柄。自動選定された銘柄には配当方針を書けないため、方針を載せたい銘柄はここに追加します。

自動で取得・計算するもの: 株価、配当利回り、利回り推移、連続増配・非減配年数、PER、PBR、配当性向、業績指標、買い時スコア、(自動選定銘柄の)銘柄名と業種。
お気に入り(★)はブラウザの localStorage にのみ保存され、リポジトリには含まれません。

## ディレクトリ構成
```
pipeline/            データ取得・計算(Python)。`python -m pipeline.fetch` / `python -m pipeline.sample`
  config.py          パスと設定ファイルの読み書き(場所の定義はここだけ)
  yahoo.py           yfinance から1銘柄分の生データを取得(再試行つき)
  screen.py          JPX一覧 + 一括取得で利回り条件の候補を選ぶ
  metrics.py         利回り・利回り推移・増配/非減配年数などの計算
  scoring.py         買い時スコア(ルール1つ=関数1つ。閾値は定数)
  sample.py          ネット不要の合成サンプル
src/                 画面(React + TypeScript)
  types.ts           stocks.json の型(pipeline の出力と対応)
  lib/               画面に依存しない純粋関数(整形、絞り込み・並べ替え)
  hooks/             データ読み込み、URLハッシュのルーティング、お気に入り
  features/list/     一覧(FilterBar / StockTable / StockList)
  features/detail/   詳細(StockDetail / FinancialsTable)
  components/charts/ SVGグラフ(LineChart / BarChart)
tests/               Python のテスト
public/data/         出力データ(stocks.json)
tickers.json         ウォッチ銘柄と配当方針(手動管理)
screening.json       自動選定の条件
```

## 開発
- `npm run check`: 型チェック + フロントのテスト + Pythonのテスト
- `npm run dev`: 開発サーバー / `npm run build`: 本番ビルド
- CI(`.github/workflows/ci.yml`)が PR ごとに同じチェックとビルドを実行します
- 指標を追加する手順: ① `pipeline/metrics.py` で計算 → ② `src/types.ts` に型を追加 → ③ 画面に表示。`src/lib/dataset.test.ts` が出力JSONと型の食い違いを検出します
- スコアの調整: `pipeline/scoring.py` の各ルールの閾値を変更し、`tests/test_scoring.py` を更新
