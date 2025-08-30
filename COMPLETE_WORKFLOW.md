# 完全なデータ処理ワークフロー

## 概要
FXと株式データの取得から、統合、BigQueryアップロード、Looker Studio可視化までの完全なワークフローです。

## 実装状況
- ✅ FXデータ取得スクリプト（fetch_fx_data.py）
- ✅ 株式データ取得スクリプト（fetch_stock_data.py）
- ✅ データ統合スクリプト（consolidate_data.py）
- ✅ BigQueryアップロードスクリプト（upload_to_bigquery.py）
- ✅ 完全自動化スクリプト（complete_workflow.sh）
- ⏳ GCP環境設定
- ⏳ Looker Studioダッシュボード作成

## 全体の流れ

```mermaid
graph TD
    A[データ取得<br/>fetch_fx_data.py<br/>fetch_stock_data.py] --> B[データ統合<br/>consolidate_data.py]
    B --> C[BigQueryアップロード<br/>upload_to_bigquery.py]
    C --> D[Looker Studio<br/>ダッシュボード]
```

## ステップ1: データ取得

### FXデータ取得
```bash
# 全通貨ペアの2024年データを取得
python fetch_fx_data.py --all --start 2024-01-01 --indicators

# 特定期間のデータを取得
python fetch_fx_data.py --pairs EURUSD USDJPY --start 2024-01-01 --end 2024-03-31

# 1時間足データを取得
python fetch_fx_data.py --all --start 2024-01-01 --interval 1h
```

### 株式データ取得
```bash
# 米国株主要銘柄を取得
python fetch_stock_data.py --us-stocks --start 2024-01-01

# 日本株主要銘柄を取得
python fetch_stock_data.py --jp-stocks --start 2024-01-01

# ファンダメンタルデータ付きで取得
python fetch_stock_data.py --tickers AAPL MSFT --start 2024-01-01 --fundamentals

# セクター別パフォーマンス
python fetch_stock_data.py --sector-performance
```

### 取得後のファイル構成
```
data/
├── fx/
│   ├── EURUSD_1d_20240830_143022.parquet
│   ├── EURUSD_1d_20240831_143045.parquet
│   ├── USDJPY_1d_20240830_143103.parquet
│   └── ... (複数の日付ファイル)
└── stocks/
    ├── AAPL_1d_20240830_150122.parquet
    ├── AAPL_1d_20240831_150145.parquet
    ├── 7203_T_1d_20240830_151234.parquet
    └── ... (複数の日付ファイル)
```

## ステップ2: データ統合

### FXデータ統合
```bash
# FXデータを統合（重複削除付き）
python consolidate_data.py --type fx --remove-duplicates

# ドライラン（実際の統合前に確認）
python consolidate_data.py --type fx --dry-run
```

### 株式データ統合
```bash
# 株式データを統合（重複削除付き）
python consolidate_data.py --type stocks --remove-duplicates

# 元ファイルを保持したまま統合
python consolidate_data.py --type stocks --keep-original
```

### 全データ一括統合
```bash
# FXと株式データを両方統合
python consolidate_data.py --type all --remove-duplicates
```

### 統合後のファイル構成
```
data/
├── fx/
│   ├── EURUSD_consolidated_20240101_20241231.parquet
│   ├── EURUSD_consolidated_20240101_20241231.csv
│   ├── USDJPY_consolidated_20240101_20241231.parquet
│   ├── USDJPY_consolidated_20240101_20241231.csv
│   └── .backup/ (元ファイルのバックアップ)
└── stocks/
    ├── AAPL_consolidated_20240101_20241231.parquet
    ├── AAPL_consolidated_20240101_20241231.csv
    ├── 7203_T_consolidated_20240101_20241231.parquet
    └── .backup/ (元ファイルのバックアップ)
```

## ステップ3: BigQueryアップロード

### 前提条件
```bash
# GCPプロジェクトの作成
gcloud projects create fx-trading-dashboard --name="FX Trading Dashboard"

# 認証設定
gcloud auth application-default login

# 環境変数設定
export GOOGLE_APPLICATION_CREDENTIALS=~/trading-credentials.json
```

### データアップロード
```bash
# FXデータのみアップロード
python upload_to_bigquery.py \
  --type fx \
  --project-id fx-trading-dashboard \
  --dataset trading_data \
  --create-views

# 株式データのみアップロード
python upload_to_bigquery.py \
  --type stocks \
  --project-id fx-trading-dashboard \
  --dataset trading_data \
  --create-views

# 両方アップロード（推奨）
python upload_to_bigquery.py \
  --type all \
  --project-id fx-trading-dashboard \
  --dataset trading_data \
  --create-views
```

### 作成されるBigQueryリソース
```
fx-trading-dashboard (プロジェクト)
└── trading_data (データセット)
    ├── fx_data (テーブル)
    ├── stock_data (テーブル)
    ├── fx_daily_view (ビュー)
    ├── stock_daily_view (ビュー)
    └── market_comparison_view (ビュー) ← Looker Studio用
```

## ステップ4: Looker Studio可視化

### データソース接続
1. [Looker Studio](https://lookerstudio.google.com/)にアクセス
2. 「作成」→「データソース」
3. 「BigQuery」を選択
4. プロジェクト: `fx-trading-dashboard`
5. データセット: `trading_data`
6. テーブル: `market_comparison_view`
7. 「接続」

### ダッシュボード作成例

#### FXダッシュボード
- 為替レート時系列チャート
- 通貨ペア別ボラティリティ
- 移動平均線（SMA20, SMA50, SMA200）
- 相関マトリックス

#### 株式ダッシュボード
- 株価推移チャート
- セクター別パフォーマンス
- 出来高分析
- ファンダメンタル指標

#### 統合ダッシュボード
- FX vs 株式パフォーマンス比較
- 市場別ボラティリティ分析
- ポートフォリオ相関
- リスク・リターン散布図

## 自動化スクリプト

### 完全自動化スクリプト
```bash
#!/bin/bash
# complete_workflow.sh

# 設定
PROJECT_ID="fx-trading-dashboard"
DATASET="trading_data"
START_DATE=$(date -v-7d +%Y-%m-%d)  # 過去7日間

echo "========================================="
echo "データ処理開始: $(date)"
echo "========================================="

# 1. データ取得
echo "Step 1: データ取得中..."
python fetch_fx_data.py --all --start $START_DATE --indicators
python fetch_stock_data.py --us-stocks --start $START_DATE
python fetch_stock_data.py --jp-stocks --start $START_DATE

# 2. データ統合
echo "Step 2: データ統合中..."
python consolidate_data.py --type all --remove-duplicates

# 3. BigQueryアップロード
echo "Step 3: BigQueryアップロード中..."
python upload_to_bigquery.py \
  --type all \
  --project-id $PROJECT_ID \
  --dataset $DATASET \
  --create-views

echo "========================================="
echo "処理完了: $(date)"
echo "Looker Studioでダッシュボードを確認してください"
echo "https://lookerstudio.google.com/"
echo "========================================="
```

### cron設定（毎日実行）
```bash
# crontabに追加
crontab -e

# 毎日朝6時に実行
0 6 * * * cd /Users/oharayousuke/trade && ./complete_workflow.sh >> logs/workflow.log 2>&1

# 毎週月曜日に週次レポート用データ取得
0 7 * * 1 cd /Users/oharayousuke/trade && python fetch_fx_data.py --all --start $(date -v-7d +%Y-%m-%d) --interval 1h >> logs/weekly.log 2>&1
```

## トラブルシューティング

### よくある問題と解決方法

#### 1. データ取得エラー
```bash
# Yahoo Finance API制限の場合
# 少し時間を空けてから再実行
sleep 60 && python fetch_fx_data.py --pairs EURUSD --start 2024-01-01

# 個別に取得
for pair in EURUSD USDJPY GBPUSD; do
  python fetch_fx_data.py --pairs $pair --start 2024-01-01
  sleep 10
done
```

#### 2. 統合時のメモリエラー
```bash
# 大量データの場合は個別に統合
python consolidate_data.py --type fx --min-files 10
python consolidate_data.py --type stocks --min-files 10
```

#### 3. BigQueryアップロードエラー
```bash
# 認証確認
gcloud auth application-default login

# プロジェクト確認
gcloud config get-value project

# 権限確認
gcloud projects get-iam-policy fx-trading-dashboard
```

#### 4. Looker Studioデータ更新
- ダッシュボード右上の「データを更新」をクリック
- データソース設定で「データの鮮度」を15分に設定

## パフォーマンス最適化

### データ取得の最適化
```bash
# 並列実行
python fetch_fx_data.py --all --start 2024-01-01 &
python fetch_stock_data.py --us-stocks --start 2024-01-01 &
wait
```

### BigQueryの最適化
```sql
-- パーティション分割テーブル作成
CREATE TABLE trading_data.fx_data_partitioned
PARTITION BY DATE(date)
CLUSTER BY currency_pair
AS SELECT * FROM trading_data.fx_data;

-- マテリアライズドビュー
CREATE MATERIALIZED VIEW trading_data.daily_summary AS
SELECT
  DATE(date) as date,
  currency_pair,
  AVG(close_price) as avg_price,
  MAX(high_price) as max_price,
  MIN(low_price) as min_price
FROM trading_data.fx_data_partitioned
GROUP BY date, currency_pair;
```

## 現在の実装状況サマリー

### 取得済みデータ
- **FXデータ**: 12通貨ペア（2024-01-01から2025-08-30）
  - EURUSD, USDJPY, GBPUSD, USDCHF, AUDUSD, USDCAD
  - NZDUSD, EURJPY, GBPJPY, EURGBP, AUDJPY, EURAUD
  - 各約432レコード、CSV形式で保存済み

- **米国株データ**: 10銘柄（2024-01-01から2025-08-30）
  - AAPL, MSFT, AMZN, GOOGL, META
  - TSLA, NVDA, BRK-B, JPM, JNJ
  - 各約417レコード、CSV形式で保存済み

- **日本株データ**: 10銘柄（2024-01-01から2025-08-30）
  - 7203.T（トヨタ）, 6758.T（ソニー）, 7974.T（任天堂）
  - 9984.T（ソフトバンクG）, 9983.T（ファストリ）
  - 8035.T（東京エレクトロン）, 6861.T（キーエンス）
  - 8306.T（三菱UFJ）, 9432.T（NTT）, 9433.T（KDDI）
  - 各約406レコード、CSV形式で保存済み

## コスト管理

### 無料枠の活用
- BigQuery: 月1TBクエリ無料
- Cloud Storage: 5GB無料
- Looker Studio: 完全無料

### コスト削減方法
1. データ統合で重複削除
2. 古いデータのアーカイブ
3. クエリの最適化
4. キャッシュの活用

### 月間コスト目安
```
データ量: 100GB
- BigQuery ストレージ: $2
- クエリ（10GB/日）: $1.5
- 合計: 約$3.5/月（約500円）
```

## 次のステップ

### 1. リアルタイムデータ
- WebSocket APIの実装
- Pub/Subでのストリーミング
- リアルタイムダッシュボード

### 2. 機械学習モデル
- BigQuery MLで価格予測
- Vertex AIでの高度な分析
- 自動売買シグナル生成

### 3. アラート機能
- Cloud Functionsでの異常検知
- メール/Slack通知
- 自動レポート生成

## 参考リンク

- [Looker Studio公式](https://lookerstudio.google.com/)
- [BigQueryドキュメント](https://cloud.google.com/bigquery/docs)
- [GCP料金計算ツール](https://cloud.google.com/products/calculator)
- [Yahoo Finance API](https://pypi.org/project/yfinance/)

## サポート

問題が発生した場合は、以下を確認してください：
1. ログファイル: `logs/workflow.log`
2. GCPコンソール: エラーログ
3. BigQueryクエリ履歴
4. Looker Studioエラーメッセージ