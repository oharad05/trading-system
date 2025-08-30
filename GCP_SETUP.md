# GCP (Google Cloud Platform) セットアップガイド

## 概要
このドキュメントでは、取引データの保存・管理・可視化のためのGCP環境のセットアップ手順を説明します。
特にLooker Studioとの連携を重視した構成になっています。

## なぜGCPを選ぶのか

### GCPの優位性（特にLooker Studioとの連携において）

1. **Looker Studioとのネイティブ統合**
   - BigQueryと直接接続、リアルタイム更新
   - 認証の簡素化（同一プロジェクト内で完結）
   - データ転送料金なし

2. **BigQueryの強力な分析機能**
   - ペタバイト級のデータを秒単位でクエリ
   - 標準SQLサポート
   - 機械学習機能（BigQuery ML）内蔵

3. **コスト効率**
   - BigQueryは使用した分だけの課金
   - 毎月1TBまでのクエリ無料
   - ストレージコストが安い（$0.02/GB/月）

4. **統合エコシステム**
   - Cloud Functions（サーバーレス処理）
   - Dataflow（ストリーム処理）
   - Vertex AI（機械学習プラットフォーム）

## アーキテクチャ概要

```
データフロー:
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│ Python Script│ --> │ Cloud Storage│ --> │   BigQuery   │
│ (データ取得) │     │   (GCS)      │     │ (データウェア │
└──────────────┘     └──────────────┘     │   ハウス)    │
                                           └──────────────┘
                                                  │
                                                  ▼
                                           ┌──────────────┐
                                           │Looker Studio │
                                           │ (可視化・    │
                                           │  ダッシュボード)│
                                           └──────────────┘
```

## セットアップ手順

### 1. GCPアカウントの作成

1. [Google Cloud Console](https://console.cloud.google.com/)にアクセス
2. Googleアカウントでログイン
3. 「無料で開始」をクリック（$300の無料クレジット付き）
4. 請求先アカウントの設定

### 2. プロジェクトの作成

```bash
# Google Cloud SDKのインストール（Mac）
brew install google-cloud-sdk

# 初期化
gcloud init

# プロジェクトの作成
gcloud projects create trading-system-project \
  --name="Trading System" \
  --set-as-default

# プロジェクトIDの確認
gcloud config get-value project
```

### 3. 必要なAPIの有効化

```bash
# Cloud Storage API
gcloud services enable storage-component.googleapis.com

# BigQuery API
gcloud services enable bigquery.googleapis.com

# Cloud Resource Manager API
gcloud services enable cloudresourcemanager.googleapis.com
```

### 4. サービスアカウントの作成

```bash
# サービスアカウントの作成
gcloud iam service-accounts create trading-system-sa \
  --display-name="Trading System Service Account"

# 必要な権限の付与
gcloud projects add-iam-policy-binding trading-system-project \
  --member="serviceAccount:trading-system-sa@trading-system-project.iam.gserviceaccount.com" \
  --role="roles/storage.admin"

gcloud projects add-iam-policy-binding trading-system-project \
  --member="serviceAccount:trading-system-sa@trading-system-project.iam.gserviceaccount.com" \
  --role="roles/bigquery.admin"

# キーファイルの生成
gcloud iam service-accounts keys create ~/trading-credentials.json \
  --iam-account=trading-system-sa@trading-system-project.iam.gserviceaccount.com

# 環境変数の設定
export GOOGLE_APPLICATION_CREDENTIALS="~/trading-credentials.json"
```

### 5. Cloud Storageバケットの作成

```bash
# バケットの作成（東京リージョン）
gsutil mb -p trading-system-project \
  -c STANDARD \
  -l asia-northeast1 \
  gs://trading-data-bucket/

# ライフサイクルポリシーの設定
cat > lifecycle.json << EOF
{
  "lifecycle": {
    "rule": [
      {
        "action": {"type": "SetStorageClass", "storageClass": "NEARLINE"},
        "condition": {"age": 30}
      },
      {
        "action": {"type": "SetStorageClass", "storageClass": "COLDLINE"},
        "condition": {"age": 90}
      },
      {
        "action": {"type": "SetStorageClass", "storageClass": "ARCHIVE"},
        "condition": {"age": 365}
      }
    ]
  }
}
EOF

gsutil lifecycle set lifecycle.json gs://trading-data-bucket/
```

### 6. BigQueryデータセットの作成

```bash
# データセットの作成
bq mk --dataset \
  --location=asia-northeast1 \
  --description="Trading data warehouse" \
  trading-system-project:trading_data

# データセットの確認
bq ls
```

## Pythonからの使用方法

### 必要なパッケージのインストール

```bash
pip install google-cloud-storage google-cloud-bigquery pandas-gbq pyarrow
```

### 環境変数の設定

```bash
# .envファイルの作成
cat > /Users/oharayousuke/trade/.env << EOF
# GCP設定
GCP_PROJECT_ID=trading-system-project
GCS_BUCKET_NAME=trading-data-bucket
GOOGLE_APPLICATION_CREDENTIALS=~/trading-credentials.json
BQ_DATASET_ID=trading_data
EOF
```

### データアップロードの例

```python
from modules.fetch_data.gcs_data_manager import GCSDataManager
import pandas as pd
import os
from dotenv import load_dotenv

# 環境変数の読み込み
load_dotenv()

# GCSマネージャーの初期化
gcs_manager = GCSDataManager(
    project_id=os.getenv('GCP_PROJECT_ID'),
    bucket_name=os.getenv('GCS_BUCKET_NAME'),
    credentials_path=os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
)

# データの準備
df = pd.read_csv('data/fx/EURUSD_daily.csv')

# GCSにアップロード
gcs_manager.upload_dataframe(
    df=df,
    gcs_path='fx/daily/EURUSD_2024.parquet',
    format='parquet'
)

# BigQueryにアップロード
gcs_manager.upload_to_bigquery(
    df=df,
    dataset_id='trading_data',
    table_id='fx_daily',
    if_exists='append'
)
```

## Looker Studio連携設定

### 1. BigQueryデータソースの接続

1. [Looker Studio](https://lookerstudio.google.com/)にアクセス
2. 「作成」→「データソース」をクリック
3. 「BigQuery」コネクタを選択
4. プロジェクト、データセット、テーブルを選択
5. 「接続」をクリック

### 2. レポート作成の例

```sql
-- Looker Studioで使用するビューの作成例
CREATE OR REPLACE VIEW trading_data.fx_performance AS
SELECT
  DATE(timestamp) as date,
  pair,
  FIRST_VALUE(close) OVER (PARTITION BY pair ORDER BY timestamp) as open,
  MAX(high) OVER (PARTITION BY pair, DATE(timestamp)) as high,
  MIN(low) OVER (PARTITION BY pair, DATE(timestamp)) as low,
  LAST_VALUE(close) OVER (PARTITION BY pair ORDER BY timestamp) as close,
  SUM(volume) OVER (PARTITION BY pair, DATE(timestamp)) as volume,
  (close - LAG(close) OVER (PARTITION BY pair ORDER BY timestamp)) / LAG(close) OVER (PARTITION BY pair ORDER BY timestamp) * 100 as pct_change
FROM
  trading_data.fx_raw
ORDER BY
  date DESC, pair;
```

### 3. 自動更新の設定

```python
# Cloud Functionsで定期実行する例
import functions_framework
from modules.fetch_data.fx_data_fetcher import FXDataFetcher
from modules.fetch_data.gcs_data_manager import GCSDataManager

@functions_framework.http
def update_fx_data(request):
    """毎日実行されるデータ更新関数"""
    
    # データ取得
    fx_fetcher = FXDataFetcher()
    data = fx_fetcher.fetch_historical_data(
        pairs=['EURUSD', 'USDJPY', 'GBPUSD'],
        start_date='2024-01-01'
    )
    
    # GCSとBigQueryに保存
    gcs_manager = GCSDataManager(
        project_id='trading-system-project',
        bucket_name='trading-data-bucket'
    )
    
    for pair, df in data.items():
        # GCSに保存
        gcs_manager.upload_dataframe(
            df=df,
            gcs_path=f'fx/daily/{pair}_{datetime.now().strftime("%Y%m%d")}.parquet'
        )
        
        # BigQueryに保存
        gcs_manager.upload_to_bigquery(
            df=df,
            dataset_id='trading_data',
            table_id='fx_daily',
            if_exists='append'
        )
    
    return {'status': 'success', 'pairs': list(data.keys())}
```

## コスト管理

### 料金の目安

| サービス | 料金 | 無料枠 |
|---------|------|-------|
| Cloud Storage | $0.020/GB/月 (Standard) | 5GB/月 |
| BigQuery ストレージ | $0.020/GB/月 | 10GB/月 |
| BigQuery クエリ | $5/TB | 1TB/月 |
| Looker Studio | 無料 | - |

### コスト削減のベストプラクティス

1. **パーティショニング**
   ```sql
   -- 日付でパーティション分割
   CREATE TABLE trading_data.fx_partitioned
   PARTITION BY DATE(timestamp)
   AS SELECT * FROM trading_data.fx_raw;
   ```

2. **クラスタリング**
   ```sql
   -- 通貨ペアでクラスタリング
   CREATE TABLE trading_data.fx_clustered
   PARTITION BY DATE(timestamp)
   CLUSTER BY pair
   AS SELECT * FROM trading_data.fx_raw;
   ```

3. **マテリアライズドビュー**
   ```sql
   -- 事前計算された集計
   CREATE MATERIALIZED VIEW trading_data.daily_summary AS
   SELECT
     DATE(timestamp) as date,
     pair,
     AVG(close) as avg_price,
     SUM(volume) as total_volume
   FROM trading_data.fx_raw
   GROUP BY date, pair;
   ```

## セキュリティのベストプラクティス

### 1. 最小権限の原則

```bash
# 読み取り専用サービスアカウント（Looker Studio用）
gcloud iam service-accounts create looker-reader \
  --display-name="Looker Studio Reader"

gcloud projects add-iam-policy-binding trading-system-project \
  --member="serviceAccount:looker-reader@trading-system-project.iam.gserviceaccount.com" \
  --role="roles/bigquery.dataViewer"
```

### 2. VPCサービスコントロール

```bash
# VPCペリメータの作成
gcloud access-context-manager perimeters create trading_perimeter \
  --resources=projects/PROJECT_NUMBER \
  --restricted-services=bigquery.googleapis.com,storage.googleapis.com \
  --title="Trading System Perimeter"
```

### 3. 監査ログ

```bash
# 監査ログの有効化
gcloud logging sinks create trading-audit-sink \
  storage.googleapis.com/trading-audit-logs \
  --log-filter='resource.type="bigquery_dataset"'
```

## トラブルシューティング

### よくある問題と解決方法

#### 1. 認証エラー
```
google.auth.exceptions.DefaultCredentialsError
```
**解決方法**:
```bash
gcloud auth application-default login
# または
export GOOGLE_APPLICATION_CREDENTIALS="path/to/credentials.json"
```

#### 2. 権限不足エラー
```
403 Forbidden: User does not have permission
```
**解決方法**:
```bash
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="user:your-email@gmail.com" \
  --role="roles/bigquery.admin"
```

#### 3. リージョンエラー
```
Dataset is not found in location
```
**解決方法**: データセットとバケットのリージョンを統一
```python
gcs_manager = GCSDataManager(
    project_id='trading-system-project',
    bucket_name='trading-data-bucket',
    location='asia-northeast1'  # 東京リージョンで統一
)
```

## モニタリングとアラート

### Cloud Monitoringの設定

```python
from google.cloud import monitoring_v3

client = monitoring_v3.AlertPolicyServiceClient()
project_name = f"projects/{project_id}"

# BigQueryのクエリコストアラート
alert_policy = monitoring_v3.AlertPolicy(
    display_name="High BigQuery Cost Alert",
    conditions=[
        monitoring_v3.AlertPolicy.Condition(
            display_name="BigQuery bytes billed",
            condition_threshold=monitoring_v3.AlertPolicy.Condition.MetricThreshold(
                filter='resource.type="bigquery_project" AND metric.type="bigquery.googleapis.com/query/billed_bytes"',
                comparison=monitoring_v3.ComparisonType.COMPARISON_GT,
                threshold_value=1099511627776,  # 1TB
                duration={"seconds": 3600}
            )
        )
    ]
)

client.create_alert_policy(name=project_name, alert_policy=alert_policy)
```

## 次のステップ

### 1. **Dataflowでのストリーム処理**
```python
# リアルタイムデータ処理パイプライン
import apache_beam as beam

pipeline = beam.Pipeline()
(pipeline
 | 'Read from Pub/Sub' >> beam.io.ReadFromPubSub(topic='trading-data')
 | 'Parse JSON' >> beam.Map(json.loads)
 | 'Add timestamp' >> beam.Map(add_timestamp)
 | 'Write to BigQuery' >> beam.io.WriteToBigQuery(
     table='trading-system-project:trading_data.realtime',
     write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND
 ))
```

### 2. **BigQuery MLでの予測モデル**
```sql
-- 価格予測モデルの作成
CREATE OR REPLACE MODEL trading_data.price_prediction
OPTIONS(
  model_type='ARIMA_PLUS',
  time_series_timestamp_col='timestamp',
  time_series_data_col='close',
  time_series_id_col='pair'
) AS
SELECT
  timestamp,
  pair,
  close
FROM
  trading_data.fx_daily;
```

### 3. **Vertex AIとの統合**
```python
from google.cloud import aiplatform

aiplatform.init(project='trading-system-project')

# AutoMLモデルのトレーニング
dataset = aiplatform.TabularDataset.create(
    display_name='trading_dataset',
    bq_source='bq://trading-system-project.trading_data.fx_features'
)

model = aiplatform.AutoMLTabularTrainingJob(
    display_name='price_prediction_model',
    optimization_prediction_type='regression'
).run(dataset=dataset)
```

## 参考リンク

- [Google Cloud ドキュメント](https://cloud.google.com/docs)
- [BigQuery ベストプラクティス](https://cloud.google.com/bigquery/docs/best-practices-performance-overview)
- [Looker Studio ドキュメント](https://support.google.com/looker-studio)
- [GCP料金計算ツール](https://cloud.google.com/products/calculator)
- [Cloud Architecture Framework](https://cloud.google.com/architecture/framework)