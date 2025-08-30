# Looker Studio可視化ガイド

## 概要
data/fx配下に取得したFXデータをLooker Studioでまとめて可視化する手順を説明します。

## 全体の流れ

```mermaid
graph LR
    A[ローカルデータ<br/>data/fx/] --> B[BigQuery<br/>アップロード]
    B --> C[ビュー作成<br/>分析用]
    C --> D[Looker Studio<br/>接続]
    D --> E[ダッシュボード<br/>作成]
```

## ステップ1: データの準備

### データ取得
```bash
# FXデータを取得（まだ取得していない場合）
python fetch_fx_data.py --all --start 2024-01-01 --indicators

# データの確認
ls -la data/fx/
```

### データの統合（重要）
同じ通貨ペアの複数ファイルを1つにまとめることで、BigQueryへのアップロードが効率的になります。

```bash
# FXデータを統合（複数の日付ファイルを1つに）
python consolidate_data.py --type fx --remove-duplicates

# 実行結果の例：
# EURUSD: 5個のファイルを統合中...
#   統合完了: 1,234行
# 保存: EURUSD_consolidated_20240101_20241231.parquet
# 保存: EURUSD_consolidated_20240101_20241231.csv

# 統合前のファイル構成：
# data/fx/
#   ├── EURUSD_1d_20240830_143022.parquet
#   ├── EURUSD_1d_20240831_143022.parquet
#   ├── EURUSD_1d_20240901_143022.parquet
#   └── ... (複数の日付ファイル)

# 統合後のファイル構成：
# data/fx/
#   ├── EURUSD_consolidated_20240101_20241231.parquet
#   ├── EURUSD_consolidated_20240101_20241231.csv
#   └── .backup/ (元ファイルのバックアップ)

# ドライラン（実際の統合前に確認）
python consolidate_data.py --type fx --dry-run

# 元ファイルを保持したまま統合
python consolidate_data.py --type fx --keep-original
```

### 株式データの統合
株式データも同様に統合できます。

```bash
# 株式データを統合
python consolidate_data.py --type stocks --remove-duplicates

# 実行結果の例：
# AAPL: 5個のファイルを統合中...
#   統合完了: 1,234行
# 保存: AAPL_consolidated_20240101_20241231.parquet
# 保存: AAPL_consolidated_20240101_20241231.csv

# 統合前のファイル構成：
# data/stocks/
#   ├── AAPL_1d_20240830_150122.parquet
#   ├── AAPL_1d_20240831_150122.parquet
#   ├── AAPL_1d_20240901_150122.parquet
#   ├── 7203_T_1d_20240830_151234.parquet  # 日本株
#   └── ... (複数の日付ファイル)

# 統合後のファイル構成：
# data/stocks/
#   ├── AAPL_consolidated_20240101_20241231.parquet
#   ├── AAPL_consolidated_20240101_20241231.csv
#   ├── 7203_T_consolidated_20240101_20241231.parquet  # 日本株
#   └── .backup/ (元ファイルのバックアップ)

# FXと株式データを両方統合
python consolidate_data.py --type all --remove-duplicates
```

## ステップ2: GCP環境のセットアップ

### 1. GCPプロジェクトの作成
```bash
# プロジェクト作成（初回のみ）
gcloud projects create fx-trading-dashboard --name="FX Trading Dashboard"

# プロジェクトIDの確認
gcloud config get-value project
```

### 2. 必要なAPIの有効化
```bash
# BigQuery APIを有効化
gcloud services enable bigquery.googleapis.com

# 請求先アカウントをリンク（必須）
gcloud beta billing accounts list
gcloud beta billing projects link fx-trading-dashboard --billing-account=BILLING_ACCOUNT_ID
```

### 3. 認証設定
```bash
# サービスアカウントの作成
gcloud iam service-accounts create looker-uploader \
  --display-name="Looker Studio Data Uploader"

# 権限の付与
gcloud projects add-iam-policy-binding fx-trading-dashboard \
  --member="serviceAccount:looker-uploader@fx-trading-dashboard.iam.gserviceaccount.com" \
  --role="roles/bigquery.admin"

# キーファイルの生成
gcloud iam service-accounts keys create ~/looker-credentials.json \
  --iam-account=looker-uploader@fx-trading-dashboard.iam.gserviceaccount.com

# 環境変数の設定
export GOOGLE_APPLICATION_CREDENTIALS=~/looker-credentials.json
```

## ステップ3: データのアップロード

### 基本的な使い方
```bash
# FXデータをBigQueryにアップロード
python upload_to_bigquery.py \
  --type fx \
  --project-id fx-trading-dashboard \
  --dataset trading_data \
  --create-views

# 株式データをBigQueryにアップロード
python upload_to_bigquery.py \
  --type stocks \
  --project-id fx-trading-dashboard \
  --dataset trading_data \
  --create-views

# FXと株式データを両方アップロード
python upload_to_bigquery.py \
  --type all \
  --project-id fx-trading-dashboard \
  --dataset trading_data \
  --create-views

# 実行結果の例：
# FXデータのアップロード中...
# アップロード成功: fx-trading-dashboard.trading_data.fx_data
# テーブル行数: 15,234
# 
# 株式データのアップロード中...
# アップロード成功: fx-trading-dashboard.trading_data.stock_data
# テーブル行数: 23,456
# 
# ビュー作成成功: fx_daily_view
# ビュー作成成功: stock_daily_view
# ビュー作成成功: market_comparison_view
```

### 詳細オプション
```bash
# 既存データを置き換える場合
python upload_to_bigquery.py \
  --type all \
  --project-id fx-trading-dashboard \
  --replace \
  --create-views

# ドライラン（実際のアップロードはしない）
python upload_to_bigquery.py \
  --type all \
  --project-id fx-trading-dashboard \
  --dry-run

# GCS経由でアップロード（大容量データの場合）
python upload_to_bigquery.py \
  --type all \
  --project-id fx-trading-dashboard \
  --use-gcs \
  --bucket-name trading-data-bucket
```

## ステップ4: Looker Studioでの可視化

### 1. データソースの接続

1. [Looker Studio](https://lookerstudio.google.com/)にアクセス
2. 「作成」→「データソース」をクリック
3. 「BigQuery」を選択
4. プロジェクト: `fx-trading-dashboard`
5. データセット: `trading_data`
6. テーブル選択（用途に応じて）:
   - FXのみ: `fx_daily_view`
   - 株式のみ: `stock_daily_view`
   - FX・株式比較: `market_comparison_view`（推奨）
7. 「接続」をクリック

### 2. ダッシュボードの作成

#### 基本的なチャート

**1. 為替レート推移（時系列チャート）**
- ディメンション: date
- 指標: close_price
- 内訳ディメンション: currency_pair
- チャートタイプ: 時系列グラフ

**2. ローソク足チャート**
- ディメンション: date
- 指標: open_price, high_price, low_price, close_price
- フィルタ: currency_pair = 'USDJPY'
- チャートタイプ: ローソク足（カスタムビジュアル）

**3. 通貨ペア別パフォーマンス**
- ディメンション: currency_pair
- 指標: 
  - AVG(daily_return_pct) as 平均リターン
  - STDDEV(daily_return_pct) as ボラティリティ
  - MAX(close_price) - MIN(close_price) as レンジ
- チャートタイプ: 表

**4. ボラティリティヒートマップ**
- 行: currency_pair
- 列: EXTRACT(MONTH FROM date)
- 値: AVG(volatility_pct)
- チャートタイプ: ピボットテーブル（条件付き書式）

**5. 移動平均線チャート**
- ディメンション: date
- 指標: close_price, sma_20, sma_50, sma_200
- フィルタ: currency_pair = 'EURUSD'
- チャートタイプ: 複合グラフ

**6. 株式パフォーマンス比較**
- ディメンション: ticker
- 指標:
  - AVG(daily_return_pct) as 平均リターン
  - MAX(close_price) - MIN(close_price) as 価格レンジ
  - SUM(dollar_volume) as 取引金額
- チャートタイプ: 表

**7. FX vs 株式ボラティリティ比較**
- ディメンション: market_type
- 内訳: symbol
- 指標: AVG(volatility_pct)
- チャートタイプ: 棒グラフ

### 3. 高度な分析

#### カスタム計算フィールドの作成

**RSI（相対力指数）の近似計算**
```sql
CASE 
  WHEN daily_return_pct > 0 THEN 100 - (100 / (1 + AVG(IF(daily_return_pct > 0, daily_return_pct, 0)) / AVG(IF(daily_return_pct < 0, ABS(daily_return_pct), 0))))
  ELSE 0
END
```

**ボリンジャーバンド**
```sql
-- 上部バンド
sma_20 + (2 * STDDEV(close_price) OVER (PARTITION BY currency_pair ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW))

-- 下部バンド
sma_20 - (2 * STDDEV(close_price) OVER (PARTITION BY currency_pair ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW))
```

**シャープレシオ**
```sql
AVG(daily_return_pct) / STDDEV(daily_return_pct) * SQRT(252)
```

### 4. インタラクティブ機能の追加

#### フィルタコントロール
1. 期間選択: 日付範囲フィルタ
2. 通貨ペア選択: ドロップダウンリスト
3. 時間足切り替え: パラメータ

#### ドリルダウン機能
1. 通貨ペアをクリック → 詳細チャートへ
2. 日付をクリック → その日の全通貨ペア表示

## ステップ5: 自動更新の設定

### Cloud Functionsで定期実行

```python
# cloud_function.py
import functions_framework
from datetime import datetime, timedelta
import subprocess

@functions_framework.http
def update_fx_data(request):
    """毎日実行される更新関数"""
    
    # 昨日のデータを取得
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    # データ取得
    subprocess.run([
        'python', 'fetch_fx_data.py',
        '--all',
        '--start', yesterday,
        '--indicators'
    ])
    
    # BigQueryにアップロード
    subprocess.run([
        'python', 'upload_to_bigquery.py',
        '--type', 'fx',
        '--project-id', 'fx-trading-dashboard'
    ])
    
    return {'status': 'success', 'date': yesterday}
```

### Cloud Schedulerでスケジュール

```bash
# Cloud Functionsのデプロイ
gcloud functions deploy update_fx_data \
  --runtime python39 \
  --trigger-http \
  --allow-unauthenticated

# 毎日朝6時に実行
gcloud scheduler jobs create http fx-daily-update \
  --schedule="0 6 * * *" \
  --uri="https://REGION-PROJECT_ID.cloudfunctions.net/update_fx_data" \
  --http-method=GET \
  --time-zone="Asia/Tokyo"
```

## ダッシュボードテンプレート

### 推奨レイアウト

```
┌─────────────────────────────────────────────────────────┐
│              FX & Stock Trading Dashboard                │
├─────────────────────────────────────────────────────────┤
│  [日付範囲]  [市場選択]  [シンボル選択]  [更新ボタン]     │
├─────────────────────────────────────────────────────────┤
│                                                          │
│          FX・株式価格推移比較（時系列）                   │
│                                                          │
├──────────────────────┬──────────────────────────────────┤
│                      │                                  │
│   FXパフォーマンス   │    株式パフォーマンス             │
│   （スコアカード）    │    （スコアカード）               │
│                      │                                  │
├──────────────────────┼──────────────────────────────────┤
│                      │                                  │
│  市場別ボラティリティ │    テクニカル指標比較            │
│   （ヒートマップ）    │    （FX vs 株式）                │
│                      │                                  │
├──────────────────────┴──────────────────────────────────┤
│              統合ポートフォリオ分析                       │
│         （相関マトリックス・リスク分析）                  │
└─────────────────────────────────────────────────────────┘
```

### KPIスコアカード

1. **本日の最大上昇通貨**
   ```sql
   MAX(daily_return_pct) WHERE date = CURRENT_DATE()
   ```

2. **週間ボラティリティ**
   ```sql
   AVG(volatility_pct) WHERE date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
   ```

3. **トレンド通貨数**
   ```sql
   COUNT(DISTINCT currency_pair) WHERE close_price > sma_50
   ```

## トラブルシューティング

### よくある問題と解決方法

#### 1. BigQueryエラー: "Dataset not found"
```bash
# データセットを手動で作成
bq mk --dataset --location=asia-northeast1 fx-trading-dashboard:trading_data
```

#### 2. 認証エラー
```bash
# 認証情報の確認
echo $GOOGLE_APPLICATION_CREDENTIALS

# 再認証
gcloud auth application-default login
```

#### 3. Looker Studioで日付が認識されない
- BigQueryビューで日付型に変換済み
- カスタムフィールドで`PARSE_DATE('%Y-%m-%d', date_string)`を使用

#### 4. データが更新されない
- Looker Studioの「データを更新」ボタンをクリック
- データソースの設定で「データの鮮度」を確認

## パフォーマンス最適化

### BigQueryの最適化

1. **パーティション分割**
   ```sql
   CREATE TABLE trading_data.fx_data_partitioned
   PARTITION BY DATE(date)
   AS SELECT * FROM trading_data.fx_data;
   ```

2. **クラスタリング**
   ```sql
   CREATE TABLE trading_data.fx_data_clustered
   PARTITION BY DATE(date)
   CLUSTER BY currency_pair
   AS SELECT * FROM trading_data.fx_data;
   ```

3. **マテリアライズドビュー**
   ```sql
   CREATE MATERIALIZED VIEW trading_data.fx_summary AS
   SELECT
     DATE(date) as date,
     currency_pair,
     AVG(close_price) as avg_price,
     MAX(high_price) as max_price,
     MIN(low_price) as min_price,
     SUM(volume) as total_volume
   FROM trading_data.fx_data
   GROUP BY date, currency_pair;
   ```

### Looker Studioの最適化

1. **データブレンディングの回避**
   - 可能な限りBigQuery側でJOIN

2. **集計の事前計算**
   - BigQueryでビューを作成

3. **フィルタの効率化**
   - ディメンションフィルタを優先

## コスト管理

### 無料枠の活用
- BigQuery: 月1TBまでのクエリ無料
- Looker Studio: 完全無料
- Cloud Functions: 月200万回まで無料

### コスト削減方法
1. パーティション分割でスキャン量削減
2. キャッシュの活用
3. 不要なデータの定期削除

## 参考リンク

- [Looker Studio公式ドキュメント](https://support.google.com/looker-studio)
- [BigQuery ベストプラクティス](https://cloud.google.com/bigquery/docs/best-practices-performance-overview)
- [Looker Studio テンプレートギャラリー](https://lookerstudio.google.com/gallery)
- [BigQuery料金計算ツール](https://cloud.google.com/products/calculator)