# JP Dividend Screener (Demo)

日本株の高配当銘柄スクリーナー(デモ用)。

> **ご注意**: このアプリはデモ用です。表示される数値や判定(買い時スコアなど)は、正確性・最新性を保証するものではなく、誤りを含む可能性があります。投資判断には使用せず、必ず企業の開示資料や証券会社の情報で確認してください。

配当利回り・利回り推移・連続増配・非減配年数・配当方針・業績指標・買い時スコアを一覧/詳細で確認する静的Webアプリ(React + TypeScript + Vite)。

- データ取得: `pipeline/`(`python -m pipeline.fetch`)(yfinance)→ `public/data/stocks.json`
- ホスティング: GitHub Pages(公開リポジトリの場合は無料枠で利用可能)。GitHub Actions が平日夕方に自動更新
- お気に入りはブラウザの localStorage に保存(サーバー不要)

## アーキテクチャ
サーバーを持たない静的サイトです。データ取得と計算は GitHub Actions 上で Python が行い、結果を1つの JSON にして、画面(React)がそれを読み込んで表示します。

```mermaid
flowchart LR
  subgraph ext["外部データ(無料)"]
    JPX["JPX 上場銘柄一覧<br/>(Excel)"]
    YF["Yahoo Finance<br/>(yfinance)"]
  end
  subgraph gha["GitHub Actions(平日18:00 JST / main への push / 手動)"]
    CI["ci: テスト・型チェック・ビルド"]
    SCR["screen: 候補の絞り込み<br/>(高利回り枠 + 優良枠)"]
    FET["fetch: 詳細取得<br/>(ウォッチ + 候補)"]
    CAL["metrics / scoring / relative<br/>指標・買い時スコア・同業比"]
    BLD["npm run build<br/>(Vite)"]
    CI --> SCR --> FET --> CAL --> JSON[("public/data/stocks.json")]
    JSON --> BLD
  end
  JPX --> SCR
  YF --> SCR
  YF --> FET
  CFG["tickers.json<br/>screening.json"] --> SCR
  CFG --> FET
  BLD --> PAGES["GitHub Pages<br/>(静的ホスティング)"]
  PAGES --> USER["ブラウザ<br/>React が stocks.json を読み込み表示<br/>(お気に入りは localStorage)"]
```

処理の流れ:
1. **ci**: Python / フロントのテスト、型チェック、ビルドを実行。失敗したらデプロイしない
2. **screen**: JPX の一覧から東証の国内株(約3,700銘柄)を取り、株価と配当履歴を一括取得して候補を絞る
3. **fetch**: ウォッチ銘柄と候補について、詳細(株価履歴・配当・財務)を1銘柄ずつ取得(再試行つき)
4. **計算**: 利回り・利回り推移・増配/非減配年数などを計算し、買い時スコアを採点。全銘柄が揃ってから同業中央値との比較で再採点
5. **build / deploy**: `stocks.json` を含めて画面をビルドし、GitHub Pages に公開

設計の方針:
- **サーバー不要・追加費用なし**: 公開時点のデータをファイルとして配信し、画面側で絞り込み・並べ替えを行う
- **取得と画面の分離**: Python が出力する `stocks.json` と、TypeScript の型(`src/types.ts`)の食い違いは、契約テスト(`src/lib/dataset.test.ts`)で検出する
- **失敗しても止めない**: スクリーニングや一部銘柄の取得が失敗しても、取れた分で更新する(欠損の指標は採点から外れる)

## 利用サービス
| サービス | 用途 | 費用 | 備考 |
|---|---|---|---|
| GitHub Pages | 静的サイトの公開 | 公開リポジトリは無料枠で利用可 | 非公開リポジトリは有料プランが必要 |
| GitHub Actions | 定期更新・CI・デプロイ | 公開リポジトリは無料枠で利用可 | 1ジョブの上限は6時間 |
| Yahoo Finance(yfinance 経由) | 株価・配当・財務データ | 無料 | **非公式**のため、仕様変更・取得制限(429)・利用規約の制約に注意。データは遅延や誤りを含みうる |
| JPX(日本取引所グループ) | 東証の上場銘柄一覧(銘柄名・業種) | 無料 | 公開されている Excel(`data_j.xlsx`)を取得。月次更新 |

## 技術スタック
| 領域 | 技術 |
|---|---|
| 画面 | React 19 / TypeScript / Vite(グラフは自前の SVG。外部のグラフライブラリは不使用) |
| データ取得・計算 | Python 3.12 / yfinance / pandas / requests / xlrd・openpyxl(Excel 読み込み) |
| テスト | pytest(指標計算・スコア・スクリーニング) / Vitest(絞り込み・並べ替え・整形・データ契約) |
| CI/CD | GitHub Actions(`ci.yml` / `pages.yml`)。Node 22 |
| データ保存 | リポジトリ内の JSON(`public/data/stocks.json`)。DB は使わない |

## 使い方
1. `tickers.json` に銘柄コードと配当方針(手動メモ)を追加
2. リポジトリの Settings → Pages → Source を「GitHub Actions」に設定
3. ローカル確認: `pip install -r requirements.txt && python -m pipeline.fetch && npm ci && npm run dev`
   (ネット無しなら `python -m pipeline.sample` で合成サンプル)

## 買い時スコア(0〜100の目安)
8つの観点で採点します。取得できなかった指標は対象外にして、満点の合計で正規化します(欠損で不利になりません。金融業は流動比率やフリーCFが取れないことが多く、その分は採点から外れます)。

| 観点 | 満点 | 見る指標 |
|---|---|---|
| 割安度 | 30 | 利回りの過去5年内の位置 / PER / PBR / 同業(取得銘柄内)の中央値との比較 |
| 配当の安定性 | 20 | 非減配年数 / 配当性向 / 純利益の黒字継続 / 連続増配年数 |
| 財務健全性 | 10 | 有利子負債/自己資本 / 流動比率 |
| 配当のキャッシュ裏付け | 10 | フリーCF ÷ 配当総額(配当カバー倍率) |
| 成長性 | 10 | 配当の年平均成長率 / 売上成長 / 利益成長 |
| 収益性 | 8 | ROE / 営業利益率 |
| タイミング | 6 | 200日移動平均との乖離 / 52週レンジ内の位置 |
| 株価の安定性・流動性 | 6 | 株価の年率変動 / 1日平均売買代金 |

**警告**: 配当性向100%超、利回り8%超、直近の純利益が赤字、直近3年以内の減配、1日平均売買代金1,000万円未満のいずれかに当てはまると、スコアの上限を69点にします(=「買い時」にならない)。

70以上=買い時、50以上=検討。同業比較は「今回取得した銘柄」の中の同業との比較で、4銘柄未満の業種は対象外です(`pipeline/relative.py`)。投資助言ではありません。閾値は `pipeline/scoring.py` で調整できます。

## 買い時利回り・買い時株価
一覧と詳細に、銘柄ごとの「買い時の目安」を表示します(買い時スコアとは別の、わかりやすい基準です)。

- **買い時利回り**: その銘柄自身の過去5年の月末利回りのうち、**高い方から上位30%に入るライン**(70パーセンタイル)。利回りがこの水準以上なら、過去と比べて割安な位置です
- **買い時株価**: 直近12ヶ月の配当 ÷ 買い時利回り(配当が変わらない前提)
- **買い時まで**: 現在の株価が買い時株価まであと何%下がる必要があるか。既に買い時利回り以上なら「買い時圏」と表示し、利回りを緑にします
- 利回りの履歴が24ヶ月未満の銘柄はラインを出しません(「-」)。詳細画面の利回り推移のグラフにも買い時ラインを引きます

注意: その銘柄の過去との比較なので、利回りが元々低い銘柄は、ラインも低くなります。減配や業績悪化で利回りが上がっている場合も「買い時圏」になるので、買い時スコアの警告・根拠とあわせて見てください。計算は `pipeline/metrics.py` の `buy_line`(定数 `BUY_LINE_QUANTILE` でパーセンタイルを変更可能)です。

## 銘柄の選び方
- `tickers.json`: 常に表示するウォッチ銘柄(配当方針メモもここ)
- `screening.json`: 東証の国内株全体から自動で追加する銘柄の条件
  - **高利回り枠**: 利回りが `min_yield`〜`max_yield`% の、利回りの高い順に上位 `max_stocks` 銘柄
  - **優良枠(`quality`)**: 利回りが低めでも、`min_nocut_years` 年以上減配なし、かつ `min_increase_years` 年以上の連続増配の銘柄(利回りは `quality.min_yield` 以上)。利回りだけで絞ると、増配を続けてきた優良銘柄が漏れるため
  - 両方に当てはまる銘柄は高利回り枠として扱い、重複しません
  - 上場銘柄一覧は JPX の公開データ、利回りと増配年数は yfinance の一括取得(直近11年の株価・配当)で概算します
  - `max_yield` は特別配当による見かけ上の高利回りを除くための上限。特別配当や記念配当で増配・減配の判定がずれることがあります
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
  relative.py        業種内の相対評価(全銘柄が揃ってから同業中央値と比較)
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
