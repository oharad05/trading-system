# AWS S3 セットアップガイド

## 概要
このドキュメントでは、取引データの保存・管理のためのAWS S3環境のセットアップ手順を説明します。

## なぜAWS S3を使うのか

### メリット
1. **スケーラビリティ**: データ量が増えても自動的にスケール
2. **耐久性**: 99.999999999%（イレブンナイン）のデータ耐久性
3. **コスト効率**: 使用した分だけの従量課金
4. **アクセス性**: どこからでもデータにアクセス可能
5. **バージョニング**: データの履歴管理が可能
6. **ライフサイクル管理**: 古いデータの自動アーカイブ

### データ管理戦略
```
S3バケット構造:
trading-data-bucket/
├── fx/                    # FXデータ
│   ├── daily/             # 日次データ
│   ├── hourly/            # 時間足データ
│   └── tick/              # ティックデータ
├── stocks/                # 株式データ
│   ├── jp/                # 日本株
│   ├── us/                # 米国株
│   └── indices/           # インデックス
├── processed/             # 処理済みデータ
│   ├── features/          # 特徴量
│   └── predictions/       # 予測結果
├── models/                # 学習済みモデル
└── backtest/              # バックテスト結果
```

## セットアップ手順

### 1. AWSアカウントの作成

1. [AWS公式サイト](https://aws.amazon.com/jp/)にアクセス
2. 「無料アカウントを作成」をクリック
3. 必要情報を入力（メールアドレス、パスワード、クレジットカード情報など）
4. 電話番号認証を完了
5. サポートプラン選択（ベーシックプランで十分）

### 2. IAMユーザーの作成

セキュリティのため、ルートアカウントではなくIAMユーザーを使用します。

```bash
# AWS CLIのインストール（Mac）
brew install awscli

# AWS CLIのインストール（その他）
pip install awscli
```

#### AWSコンソールでの設定

1. [IAMコンソール](https://console.aws.amazon.com/iam/)にアクセス
2. 「ユーザー」→「ユーザーを追加」
3. ユーザー名: `trading-system-user`
4. アクセスの種類: 「プログラムによるアクセス」にチェック
5. 権限の設定: 「既存のポリシーを直接アタッチ」
   - `AmazonS3FullAccess`を選択（本番環境では最小権限にすること）
6. タグの追加（オプション）
7. 確認して作成
8. **アクセスキーIDとシークレットアクセスキーを安全に保存**

### 3. S3バケットの作成

#### AWS CLIを使用する場合

```bash
# AWS CLIの設定
aws configure
# 以下を入力:
# AWS Access Key ID: [取得したアクセスキー]
# AWS Secret Access Key: [取得したシークレットキー]
# Default region name: ap-northeast-1  # 東京リージョン
# Default output format: json

# バケットの作成
aws s3 mb s3://trading-data-bucket --region ap-northeast-1

# バージョニングの有効化
aws s3api put-bucket-versioning \
  --bucket trading-data-bucket \
  --versioning-configuration Status=Enabled

# 暗号化の有効化
aws s3api put-bucket-encryption \
  --bucket trading-data-bucket \
  --server-side-encryption-configuration '{
    "Rules": [
      {
        "ApplyServerSideEncryptionByDefault": {
          "SSEAlgorithm": "AES256"
        }
      }
    ]
  }'
```

#### Pythonスクリプトを使用する場合

```python
import boto3

# S3クライアントの作成
s3 = boto3.client('s3', region_name='ap-northeast-1')

# バケットの作成
bucket_name = 'trading-data-bucket'
s3.create_bucket(
    Bucket=bucket_name,
    CreateBucketConfiguration={'LocationConstraint': 'ap-northeast-1'}
)

print(f"バケット作成完了: {bucket_name}")
```

### 4. ライフサイクルポリシーの設定

古いデータを自動的にアーカイブしてコストを削減します。

```python
lifecycle_configuration = {
    'Rules': [
        {
            'ID': 'ArchiveOldData',
            'Status': 'Enabled',
            'Transitions': [
                {
                    'Days': 30,
                    'StorageClass': 'STANDARD_IA'  # 30日後
                },
                {
                    'Days': 90,
                    'StorageClass': 'GLACIER'  # 90日後
                },
                {
                    'Days': 365,
                    'StorageClass': 'DEEP_ARCHIVE'  # 1年後
                }
            ]
        }
    ]
}

s3.put_bucket_lifecycle_configuration(
    Bucket=bucket_name,
    LifecycleConfiguration=lifecycle_configuration
)
```

### 5. 環境変数の設定

#### Macの場合（.zshrc または .bash_profile）

```bash
echo 'export AWS_ACCESS_KEY_ID="your_access_key"' >> ~/.zshrc
echo 'export AWS_SECRET_ACCESS_KEY="your_secret_key"' >> ~/.zshrc
echo 'export AWS_DEFAULT_REGION="ap-northeast-1"' >> ~/.zshrc
source ~/.zshrc
```

#### .envファイルを使用する場合

```bash
# .envファイルの作成
cat > /Users/oharayousuke/trade/.env << EOF
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_DEFAULT_REGION=ap-northeast-1
S3_BUCKET_NAME=trading-data-bucket
EOF
```

**重要**: .envファイルを.gitignoreに追加してください

```bash
echo ".env" >> /Users/oharayousuke/trade/.gitignore
```

### 6. 必要なPythonパッケージのインストール

```bash
pip install boto3 python-dotenv pandas pyarrow
```

## 使用例

### データのアップロード

```python
from modules.fetch_data.s3_data_manager import S3DataManager
import pandas as pd
import os
from dotenv import load_dotenv

# 環境変数の読み込み
load_dotenv()

# S3マネージャーの初期化
s3_manager = S3DataManager(
    bucket_name=os.getenv('S3_BUCKET_NAME'),
    aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
)

# データの準備
df = pd.read_csv('data/fx/EURUSD_daily.csv')

# S3にアップロード
s3_manager.upload_dataframe(
    df=df,
    s3_key='fx/daily/EURUSD_2024.parquet',
    format='parquet',
    compress=True
)
```

### データのダウンロード

```python
# S3からデータをダウンロード
df = s3_manager.download_dataframe(
    s3_key='fx/daily/EURUSD_2024.parquet'
)

print(f"データサイズ: {len(df)} 行")
```

### ローカルディレクトリの同期

```python
# ローカルのデータをS3に同期
uploaded_count = s3_manager.sync_local_to_s3(
    local_dir='/Users/oharayousuke/trade/data/fx',
    s3_prefix='fx',
    file_pattern='*.csv'
)

print(f"{uploaded_count} ファイルをアップロード")
```

## コスト管理

### 料金の目安（東京リージョン）

| ストレージクラス | 料金（GB/月） | アクセス頻度 |
|---------------|------------|----------|
| S3 Standard | $0.025 | 頻繁 |
| S3 Standard-IA | $0.019 | 月1回程度 |
| S3 Glacier Instant | $0.005 | 年数回 |
| S3 Glacier Flexible | $0.0045 | まれ |
| S3 Glacier Deep Archive | $0.002 | アーカイブ |

### コスト削減のベストプラクティス

1. **ライフサイクルポリシーの活用**
   - 古いデータは自動的に安価なストレージクラスへ移行

2. **データの圧縮**
   - Parquet形式 + gzip圧縮で70-90%のサイズ削減

3. **不要なバージョンの削除**
   - バージョニングで蓄積した古いバージョンを定期削除

4. **CloudWatchでの監視**
   ```bash
   # 月次コストアラームの設定
   aws cloudwatch put-metric-alarm \
     --alarm-name s3-cost-alarm \
     --alarm-description "S3 monthly cost alert" \
     --metric-name EstimatedCharges \
     --namespace AWS/Billing \
     --statistic Maximum \
     --period 86400 \
     --threshold 10 \
     --comparison-operator GreaterThanThreshold
   ```

## セキュリティのベストプラクティス

### 1. IAM権限の最小化

本番環境では、必要最小限の権限のみを付与：

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::trading-data-bucket/*",
        "arn:aws:s3:::trading-data-bucket"
      ]
    }
  ]
}
```

### 2. バケットポリシーの設定

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyInsecureConnections",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::trading-data-bucket/*",
        "arn:aws:s3:::trading-data-bucket"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
```

### 3. MFA削除の有効化

重要なデータの削除にMFA認証を要求：

```bash
aws s3api put-bucket-versioning \
  --bucket trading-data-bucket \
  --versioning-configuration Status=Enabled,MFADelete=Enabled \
  --mfa "arn:aws:iam::ACCOUNT-ID:mfa/USERNAME MFA-CODE"
```

### 4. アクセスログの有効化

```bash
aws s3api put-bucket-logging \
  --bucket trading-data-bucket \
  --bucket-logging-status '{
    "LoggingEnabled": {
      "TargetBucket": "trading-logs-bucket",
      "TargetPrefix": "s3-access-logs/"
    }
  }'
```

## トラブルシューティング

### よくある問題と解決方法

#### 1. 認証エラー
```
Error: Unable to locate credentials
```
**解決方法**: 環境変数またはAWS CLIの設定を確認

```bash
aws configure list
```

#### 2. バケット名の重複
```
Error: Bucket name already exists
```
**解決方法**: グローバルで一意なバケット名を使用

```python
import uuid
bucket_name = f"trading-data-{uuid.uuid4().hex[:8]}"
```

#### 3. リージョンエラー
```
Error: The bucket you are attempting to access must be addressed using the specified endpoint
```
**解決方法**: 正しいリージョンを指定

```python
s3 = boto3.client('s3', region_name='ap-northeast-1')
```

## モニタリングとアラート

### CloudWatchメトリクスの設定

```python
import boto3

cloudwatch = boto3.client('cloudwatch', region_name='ap-northeast-1')

# バケットサイズの監視
cloudwatch.put_metric_alarm(
    AlarmName='S3-BucketSize-Alert',
    ComparisonOperator='GreaterThanThreshold',
    EvaluationPeriods=1,
    MetricName='BucketSizeBytes',
    Namespace='AWS/S3',
    Period=86400,
    Statistic='Average',
    Threshold=10737418240.0,  # 10GB
    ActionsEnabled=True,
    AlarmDescription='Alert when S3 bucket exceeds 10GB'
)
```

## バックアップ戦略

### クロスリージョンレプリケーション

災害対策として別リージョンへの自動バックアップ：

```bash
aws s3api put-bucket-replication \
  --bucket trading-data-bucket \
  --replication-configuration '{
    "Role": "arn:aws:iam::ACCOUNT-ID:role/replication-role",
    "Rules": [
      {
        "ID": "ReplicateAll",
        "Priority": 1,
        "Status": "Enabled",
        "Destination": {
          "Bucket": "arn:aws:s3:::trading-data-backup-bucket",
          "StorageClass": "STANDARD_IA"
        }
      }
    ]
  }'
```

## 次のステップ

1. **AWS Lambda**との連携
   - データ処理の自動化
   - リアルタイムトリガー

2. **Amazon Athena**でのクエリ
   - S3データに対するSQL実行
   - データ分析の効率化

3. **AWS Glue**でのETL処理
   - データの自動変換
   - データカタログの管理

4. **Amazon SageMaker**との統合
   - 機械学習モデルのトレーニング
   - エンドポイントのデプロイ

## 参考リンク

- [AWS S3公式ドキュメント](https://docs.aws.amazon.com/s3/)
- [Boto3ドキュメント](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [AWS料金計算ツール](https://calculator.aws/)
- [AWS Well-Architected Framework](https://aws.amazon.com/architecture/well-architected/)
- [S3のベストプラクティス](https://docs.aws.amazon.com/AmazonS3/latest/userguide/security-best-practices.html)