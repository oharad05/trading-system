"""
AWS S3データ管理モジュール
S3バケットへのデータアップロード、ダウンロード、管理機能を提供
"""

import os
import json
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import logging
from pathlib import Path
import io
import gzip
import pickle

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class S3DataManager:
    """AWS S3データ管理クラス"""
    
    def __init__(
        self,
        bucket_name: str,
        aws_access_key_id: Optional[str] = None,
        aws_secret_access_key: Optional[str] = None,
        region_name: str = 'ap-northeast-1'  # 東京リージョン
    ):
        """
        初期化
        
        Args:
            bucket_name: S3バケット名
            aws_access_key_id: AWSアクセスキー（環境変数から取得する場合はNone）
            aws_secret_access_key: AWSシークレットキー（環境変数から取得する場合はNone）
            region_name: AWSリージョン
        """
        self.bucket_name = bucket_name
        self.region_name = region_name
        
        # S3クライアントの初期化
        try:
            if aws_access_key_id and aws_secret_access_key:
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=aws_access_key_id,
                    aws_secret_access_key=aws_secret_access_key,
                    region_name=region_name
                )
                self.s3_resource = boto3.resource(
                    's3',
                    aws_access_key_id=aws_access_key_id,
                    aws_secret_access_key=aws_secret_access_key,
                    region_name=region_name
                )
            else:
                # 環境変数またはIAMロールから認証情報を取得
                self.s3_client = boto3.client('s3', region_name=region_name)
                self.s3_resource = boto3.resource('s3', region_name=region_name)
            
            # バケットの存在確認
            self._check_bucket_exists()
            logger.info(f"S3接続成功: {bucket_name}")
            
        except NoCredentialsError:
            logger.error("AWS認証情報が見つかりません")
            raise
        except Exception as e:
            logger.error(f"S3初期化エラー: {e}")
            raise
    
    def _check_bucket_exists(self):
        """バケットの存在確認と作成"""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                logger.info(f"バケット作成中: {self.bucket_name}")
                self.create_bucket()
    
    def create_bucket(self):
        """S3バケットを作成"""
        try:
            if self.region_name == 'us-east-1':
                self.s3_client.create_bucket(Bucket=self.bucket_name)
            else:
                self.s3_client.create_bucket(
                    Bucket=self.bucket_name,
                    CreateBucketConfiguration={'LocationConstraint': self.region_name}
                )
            
            # バージョニングを有効化
            self.s3_client.put_bucket_versioning(
                Bucket=self.bucket_name,
                VersioningConfiguration={'Status': 'Enabled'}
            )
            
            # ライフサイクルポリシーを設定（古いデータの自動アーカイブ）
            self._set_lifecycle_policy()
            
            logger.info(f"バケット作成完了: {self.bucket_name}")
            
        except ClientError as e:
            logger.error(f"バケット作成エラー: {e}")
            raise
    
    def _set_lifecycle_policy(self):
        """ライフサイクルポリシーを設定"""
        lifecycle_policy = {
            'Rules': [
                {
                    'ID': 'ArchiveOldData',
                    'Status': 'Enabled',
                    'Transitions': [
                        {
                            'Days': 30,
                            'StorageClass': 'STANDARD_IA'  # 30日後に低頻度アクセスストレージへ
                        },
                        {
                            'Days': 90,
                            'StorageClass': 'GLACIER'  # 90日後にGlacierへ
                        }
                    ]
                },
                {
                    'ID': 'DeleteOldVersions',
                    'Status': 'Enabled',
                    'NoncurrentVersionExpiration': {
                        'NoncurrentDays': 7  # 古いバージョンを7日後に削除
                    }
                }
            ]
        }
        
        try:
            self.s3_client.put_bucket_lifecycle_configuration(
                Bucket=self.bucket_name,
                LifecycleConfiguration=lifecycle_policy
            )
            logger.info("ライフサイクルポリシー設定完了")
        except ClientError as e:
            logger.warning(f"ライフサイクルポリシー設定エラー: {e}")
    
    def upload_dataframe(
        self,
        df: pd.DataFrame,
        s3_key: str,
        format: str = 'parquet',
        compress: bool = True
    ) -> bool:
        """
        DataFrameをS3にアップロード
        
        Args:
            df: アップロードするDataFrame
            s3_key: S3キー（パス）
            format: ファイル形式 ('parquet', 'csv', 'json', 'pickle')
            compress: 圧縮するかどうか
        
        Returns:
            bool: 成功/失敗
        """
        try:
            buffer = io.BytesIO()
            
            # フォーマットに応じて保存
            if format == 'parquet':
                df.to_parquet(buffer, index=True, compression='gzip' if compress else None)
                content_type = 'application/octet-stream'
            elif format == 'csv':
                text_buffer = io.StringIO()
                df.to_csv(text_buffer, index=True)
                if compress:
                    buffer = io.BytesIO()
                    with gzip.GzipFile(fileobj=buffer, mode='wb') as gz:
                        gz.write(text_buffer.getvalue().encode('utf-8'))
                else:
                    buffer = io.BytesIO(text_buffer.getvalue().encode('utf-8'))
                content_type = 'text/csv'
            elif format == 'json':
                json_str = df.to_json(orient='records', date_format='iso')
                if compress:
                    buffer = io.BytesIO()
                    with gzip.GzipFile(fileobj=buffer, mode='wb') as gz:
                        gz.write(json_str.encode('utf-8'))
                else:
                    buffer = io.BytesIO(json_str.encode('utf-8'))
                content_type = 'application/json'
            elif format == 'pickle':
                pickle.dump(df, buffer)
                content_type = 'application/octet-stream'
            else:
                raise ValueError(f"未対応のフォーマット: {format}")
            
            # S3にアップロード
            buffer.seek(0)
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=s3_key,
                Body=buffer.getvalue(),
                ContentType=content_type,
                Metadata={
                    'format': format,
                    'compressed': str(compress),
                    'upload_time': datetime.now().isoformat(),
                    'rows': str(len(df)),
                    'columns': str(len(df.columns))
                }
            )
            
            logger.info(f"アップロード成功: s3://{self.bucket_name}/{s3_key}")
            return True
            
        except Exception as e:
            logger.error(f"アップロードエラー: {e}")
            return False
    
    def download_dataframe(
        self,
        s3_key: str,
        format: Optional[str] = None
    ) -> pd.DataFrame:
        """
        S3からDataFrameをダウンロード
        
        Args:
            s3_key: S3キー（パス）
            format: ファイル形式（Noneの場合はメタデータから判定）
        
        Returns:
            pd.DataFrame: ダウンロードしたデータ
        """
        try:
            # オブジェクトを取得
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key=s3_key
            )
            
            # メタデータからフォーマットを判定
            if format is None:
                metadata = response.get('Metadata', {})
                format = metadata.get('format', 'parquet')
            
            compressed = response.get('Metadata', {}).get('compressed', 'False') == 'True'
            
            # データを読み込み
            body = response['Body'].read()
            buffer = io.BytesIO(body)
            
            # フォーマットに応じて読み込み
            if format == 'parquet':
                df = pd.read_parquet(buffer)
            elif format == 'csv':
                if compressed:
                    with gzip.GzipFile(fileobj=buffer, mode='rb') as gz:
                        df = pd.read_csv(gz, index_col=0)
                else:
                    df = pd.read_csv(buffer, index_col=0)
            elif format == 'json':
                if compressed:
                    with gzip.GzipFile(fileobj=buffer, mode='rb') as gz:
                        json_str = gz.read().decode('utf-8')
                else:
                    json_str = body.decode('utf-8')
                df = pd.read_json(json_str, orient='records')
            elif format == 'pickle':
                df = pickle.load(buffer)
            else:
                raise ValueError(f"未対応のフォーマット: {format}")
            
            logger.info(f"ダウンロード成功: s3://{self.bucket_name}/{s3_key}")
            return df
            
        except ClientError as e:
            logger.error(f"ダウンロードエラー: {e}")
            return pd.DataFrame()
    
    def list_objects(
        self,
        prefix: str = '',
        max_keys: int = 1000
    ) -> List[Dict[str, Any]]:
        """
        S3オブジェクトのリストを取得
        
        Args:
            prefix: プレフィックス（フォルダパス）
            max_keys: 取得する最大オブジェクト数
        
        Returns:
            List[Dict]: オブジェクト情報のリスト
        """
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix,
                MaxKeys=max_keys
            )
            
            objects = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    objects.append({
                        'Key': obj['Key'],
                        'Size': obj['Size'],
                        'LastModified': obj['LastModified'],
                        'StorageClass': obj.get('StorageClass', 'STANDARD')
                    })
            
            logger.info(f"オブジェクト一覧取得: {len(objects)} 件")
            return objects
            
        except ClientError as e:
            logger.error(f"リスト取得エラー: {e}")
            return []
    
    def delete_object(self, s3_key: str) -> bool:
        """
        S3オブジェクトを削除
        
        Args:
            s3_key: S3キー（パス）
        
        Returns:
            bool: 成功/失敗
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=s3_key
            )
            logger.info(f"削除成功: s3://{self.bucket_name}/{s3_key}")
            return True
            
        except ClientError as e:
            logger.error(f"削除エラー: {e}")
            return False
    
    def copy_object(
        self,
        source_key: str,
        dest_key: str,
        dest_bucket: Optional[str] = None
    ) -> bool:
        """
        S3オブジェクトをコピー
        
        Args:
            source_key: コピー元のS3キー
            dest_key: コピー先のS3キー
            dest_bucket: コピー先バケット（Noneの場合は同じバケット）
        
        Returns:
            bool: 成功/失敗
        """
        try:
            if dest_bucket is None:
                dest_bucket = self.bucket_name
            
            copy_source = {'Bucket': self.bucket_name, 'Key': source_key}
            
            self.s3_client.copy_object(
                CopySource=copy_source,
                Bucket=dest_bucket,
                Key=dest_key
            )
            
            logger.info(f"コピー成功: {source_key} -> {dest_key}")
            return True
            
        except ClientError as e:
            logger.error(f"コピーエラー: {e}")
            return False
    
    def get_object_metadata(self, s3_key: str) -> Dict[str, Any]:
        """
        オブジェクトのメタデータを取得
        
        Args:
            s3_key: S3キー
        
        Returns:
            Dict: メタデータ
        """
        try:
            response = self.s3_client.head_object(
                Bucket=self.bucket_name,
                Key=s3_key
            )
            
            metadata = {
                'ContentLength': response['ContentLength'],
                'ContentType': response['ContentType'],
                'LastModified': response['LastModified'],
                'Metadata': response.get('Metadata', {}),
                'StorageClass': response.get('StorageClass', 'STANDARD')
            }
            
            return metadata
            
        except ClientError as e:
            logger.error(f"メタデータ取得エラー: {e}")
            return {}
    
    def create_presigned_url(
        self,
        s3_key: str,
        expiration: int = 3600
    ) -> Optional[str]:
        """
        署名付きURLを生成（一時的なアクセス用）
        
        Args:
            s3_key: S3キー
            expiration: 有効期限（秒）
        
        Returns:
            str: 署名付きURL
        """
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': s3_key},
                ExpiresIn=expiration
            )
            logger.info(f"署名付きURL生成: {s3_key}")
            return url
            
        except ClientError as e:
            logger.error(f"URL生成エラー: {e}")
            return None
    
    def sync_local_to_s3(
        self,
        local_dir: str,
        s3_prefix: str = '',
        file_pattern: str = '*'
    ) -> int:
        """
        ローカルディレクトリをS3に同期
        
        Args:
            local_dir: ローカルディレクトリパス
            s3_prefix: S3プレフィックス
            file_pattern: ファイルパターン
        
        Returns:
            int: アップロードしたファイル数
        """
        local_path = Path(local_dir)
        if not local_path.exists():
            logger.error(f"ディレクトリが存在しません: {local_dir}")
            return 0
        
        uploaded_count = 0
        
        for file_path in local_path.glob(f"**/{file_pattern}"):
            if file_path.is_file():
                relative_path = file_path.relative_to(local_path)
                s3_key = f"{s3_prefix}/{relative_path}" if s3_prefix else str(relative_path)
                
                # ファイル拡張子に応じてアップロード
                if file_path.suffix == '.csv':
                    df = pd.read_csv(file_path, index_col=0)
                    success = self.upload_dataframe(df, s3_key, format='csv')
                elif file_path.suffix == '.parquet':
                    df = pd.read_parquet(file_path)
                    success = self.upload_dataframe(df, s3_key, format='parquet')
                else:
                    # その他のファイルは直接アップロード
                    try:
                        with open(file_path, 'rb') as f:
                            self.s3_client.put_object(
                                Bucket=self.bucket_name,
                                Key=s3_key,
                                Body=f
                            )
                        success = True
                    except Exception as e:
                        logger.error(f"ファイルアップロードエラー: {e}")
                        success = False
                
                if success:
                    uploaded_count += 1
        
        logger.info(f"同期完了: {uploaded_count} ファイルアップロード")
        return uploaded_count


def main():
    """メイン実行関数（テスト用）"""
    # 環境変数からAWS認証情報を取得することを推奨
    # export AWS_ACCESS_KEY_ID=your_access_key
    # export AWS_SECRET_ACCESS_KEY=your_secret_key
    
    # S3マネージャーの初期化
    s3_manager = S3DataManager(
        bucket_name='trading-data-bucket',
        region_name='ap-northeast-1'
    )
    
    # テストデータの作成
    test_df = pd.DataFrame({
        'date': pd.date_range('2024-01-01', periods=100),
        'price': np.random.randn(100).cumsum() + 100,
        'volume': np.random.randint(1000, 10000, 100)
    })
    
    # データのアップロード
    s3_key = 'test_data/sample_data.parquet'
    success = s3_manager.upload_dataframe(test_df, s3_key, format='parquet')
    
    if success:
        print(f"アップロード成功: {s3_key}")
        
        # データのダウンロード
        downloaded_df = s3_manager.download_dataframe(s3_key)
        print(f"ダウンロードしたデータ: {len(downloaded_df)} 行")
        
        # オブジェクト一覧の取得
        objects = s3_manager.list_objects(prefix='test_data/')
        for obj in objects:
            print(f"  - {obj['Key']}: {obj['Size']} bytes")


if __name__ == "__main__":
    main()