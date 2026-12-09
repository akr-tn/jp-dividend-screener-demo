# 高配当株マネージャー

> **ご注意**: このアプリはデモ用です。表示される数値や判定(買い時スコアなど)は、正確性・最新性を保証するものではなく、誤りを含む可能性があります。投資判断には使用せず、必ず企業の開示資料や証券会社の情報で確認してください。

配当利回り・利回り推移・連続増配・非減配年数・配当方針・業績指標・買い時スコアを一覧/詳細で確認する静的Webアプリ。

- データ取得: `scripts/fetch_data.py`(yfinance)→ `web/data/stocks.json`
- ホスティング: GitHub Pages(公開リポジトリの場合は無料枠で利用可能)。GitHub Actions が平日夕方に自動更新
- お気に入りはブラウザの localStorage に保存(サーバー不要)

## 使い方
1. `tickers.json` に銘柄コードと配当方針(手動メモ)を追加
2. リポジトリの Settings → Pages → Source を「GitHub Actions」に設定
3. ローカル確認: `pip install yfinance && python scripts/fetch_data.py && python -m http.server -d web`
   (ネット無しなら `python scripts/make_sample.py` で合成サンプル)

## 買い時スコア(0〜100の目安)
利回りの過去5年内パーセンタイル(35)/PER(10)/PBR(10)/200日線乖離(15)/配当性向(15)/非減配年数(15)を、取得できた項目で正規化。
70以上=買い時、50以上=検討。投資助言ではありません。

## 銘柄の選び方
- `tickers.json`: 常に表示するウォッチ銘柄(配当方針メモもここ)
- `screening.json`: 東証の国内株全体から、利回りが `min_yield`〜`max_yield`% の上位 `max_stocks` 銘柄を自動追加
  - 上場銘柄一覧は JPX の無料公開データ、利回りは yfinance の一括取得で概算(直近12ヶ月の配当/株価)
  - `max_yield` は特別配当による見かけ上の高利回りを除くための上限
  - スクリーニングに失敗した場合はウォッチ銘柄のみで更新
