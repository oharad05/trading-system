"""
Google Cloud Storage データ管理モジュール
GCSバケットへのデータアップロード、ダウンロード、BigQuery連携機能を提供
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Union
import logging
from pathlib import Path
import io
import gzip
import pickle
from google.cloud import storage
from google.cloud import bigquery
from google.cloud.exceptions import NotFound, Conflict
from google.oauth2 import service_account

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GCSDataManager:
    """Google Cloud Storage データ管理クラス"""
    
    def __init__(
        self,
        project_id: str,
        bucket_name: str,
        credentials_path: Optional[str] = None,
        location: str = 'asia-northeast1'  # 東京リージョン
    ):
        """
        初期化
        
        Args:
            project_id: GCPプロジェクトID
            bucket_name: GCSバケット名
            credentials_path: サービスアカウントキーのパス
            location: バケットのロケーション
        """
        self.project_id = project_id
        self.bucket_name = bucket_name
        self.location = location
        
        # 認証情報の設定
        if credentials_path:
            credentials = service_account.Credentials.from_service_account_file(
                credentials_path
            )
            self.storage_client = storage.Client(
                project=project_id,
                credentials=credentials
            )
            self.bq_client = bigquery.Client(
                project=project_id,
                credentials=credentials
            )
        else:
            # 環境変数GOOGLE_APPLICATION_CREDENTIALSから取得
            self.storage_client = storage.Client(project=project_id)
            self.bq_client = bigquery.Client(project=project_id)
        
        # バケットの初期化
        self._initialize_bucket()
        
        logger.info(f"GCS接続成功: {bucket_name}")
    
    def _initialize_bucket(self):
        """バケットの存在確認と作成"""
        try:
            self.bucket = self.storage_client.bucket(self.bucket_name)
            if not self.bucket.exists():
                self.create_bucket()
            else:
                logger.info(f"既存のバケットを使用: {self.bucket_name}")
        except Exception as e:
            logger.error(f"バケット初期化エラー: {e}")
            raise
    
    def create_bucket(self):
        """GCSバケットを作成"""
        try:
            bucket = self.storage_client.bucket(self.bucket_name)
            bucket.location = self.location
            bucket.storage_class = 'STANDARD'
            
            # ライフサイクルルールの設定
            bucket.add_lifecycle_rule(
                action={'type': 'SetStorageClass', 'storageClass': 'NEARLINE'},
                condition={'age': 30}  # 30日後にNEARLINEへ
            )
            bucket.add_lifecycle_rule(
                action={'type': 'SetStorageClass', 'storageClass': 'COLDLINE'},
                condition={'age': 90}  # 90日後にCOLDLINEへ
            )
            bucket.add_lifecycle_rule(
                action={'type': 'SetStorageClass', 'storageClass': 'ARCHIVE'},
                condition={'age': 365}  # 1年後にARCHIVEへ
            )
            
            # バージョニングを有効化
            bucket.versioning_enabled = True
            
            # バケットを作成
            bucket = self.storage_client.create_bucket(bucket)
            
            logger.info(f"バケット作成完了: {self.bucket_name}")
            self.bucket = bucket
            
        except Conflict:
            logger.info(f"バケットは既に存在します: {self.bucket_name}")
            self.bucket = self.storage_client.bucket(self.bucket_name)
        except Exception as e:
            logger.error(f"バケット作成エラー: {e}")
            raise
    
    def upload_dataframe(
        self,
        df: pd.DataFrame,
        gcs_path: str,
        format: str = 'parquet',
        compress: bool = True,
        metadata: Optional[Dict] = None
    ) -> bool:
        """
        DataFrameをGCSにアップロード
        
        Args:
            df: アップロードするDataFrame
            gcs_path: GCSパス
            format: ファイル形式 ('parquet', 'csv', 'json', 'avro')
            compress: 圧縮するかどうか
            metadata: カスタムメタデータ
        
        Returns:
            bool: 成功/失敗
        """
        try:
            blob = self.bucket.blob(gcs_path)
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
            elif format == 'avro':
                # Avro形式（BigQueryとの互換性が高い）
                df.to_parquet(buffer, index=True, engine='pyarrow')
                content_type = 'application/avro'
            else:
                raise ValueError(f"未対応のフォーマット: {format}")
            
            # メタデータの設定
            blob.metadata = metadata or {}
            blob.metadata.update({
                'format': format,
                'compressed': str(compress),
                'upload_time': datetime.now().isoformat(),
                'rows': str(len(df)),
                'columns': str(len(df.columns))
            })
            
            # アップロード
            buffer.seek(0)
            blob.upload_from_file(buffer, content_type=content_type)
            
            logger.info(f"アップロード成功: gs://{self.bucket_name}/{gcs_path}")
            return True
            
        except Exception as e:
            logger.error(f"アップロードエラー: {e}")
            return False
    
    def download_dataframe(
        self,
        gcs_path: str,
        format: Optional[str] = None
    ) -> pd.DataFrame:
        """
        GCSからDataFrameをダウンロード
        
        Args:
            gcs_path: GCSパス
            format: ファイル形式
        
        Returns:
            pd.DataFrame: ダウンロードしたデータ
        """
        try:
            blob = self.bucket.blob(gcs_path)
            
            if not blob.exists():
                logger.error(f"ファイルが存在しません: {gcs_path}")
                return pd.DataFrame()
            
            # メタデータからフォーマットを判定
            if format is None:
                blob.reload()  # メタデータを取得
                metadata = blob.metadata or {}
                format = metadata.get('format', 'parquet')
            
            compressed = blob.metadata.get('compressed', 'False') == 'True' if blob.metadata else False
            
            # データをダウンロード
            buffer = io.BytesIO()
            blob.download_to_file(buffer)
            buffer.seek(0)
            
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
                    json_str = buffer.read().decode('utf-8')
                df = pd.read_json(json_str, orient='records')
            elif format == 'avro':
                df = pd.read_parquet(buffer, engine='pyarrow')
            else:
                raise ValueError(f"未対応のフォーマット: {format}")
            
            logger.info(f"ダウンロード成功: gs://{self.bucket_name}/{gcs_path}")
            return df
            
        except Exception as e:
            logger.error(f"ダウンロードエラー: {e}")
            return pd.DataFrame()
    
    def upload_to_bigquery(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        table_id: str,
        if_exists: str = 'replace'
    ) -> bool:
        """
        DataFrameをBigQueryにアップロード
        
        Args:
            df: アップロードするDataFrame
            dataset_id: データセットID
            table_id: テーブルID
            if_exists: 'replace', 'append', 'fail'
        
        Returns:
            bool: 成功/失敗
        """
        try:
            # データセットの作成（存在しない場合）
            dataset_ref = self.bq_client.dataset(dataset_id)
            try:
                self.bq_client.get_dataset(dataset_ref)
            except NotFound:
                dataset = bigquery.Dataset(dataset_ref)
                dataset.location = self.location
                dataset = self.bq_client.create_dataset(dataset)
                logger.info(f"データセット作成: {dataset_id}")
            
            # テーブル参照
            table_ref = dataset_ref.table(table_id)
            
            # ジョブ設定
            job_config = bigquery.LoadJobConfig()
            
            if if_exists == 'replace':
                job_config.write_disposition = bigquery.WriteDisposition.WRITE_TRUNCATE
            elif if_exists == 'append':
                job_config.write_disposition = bigquery.WriteDisposition.WRITE_APPEND
            else:
                job_config.write_disposition = bigquery.WriteDisposition.WRITE_EMPTY
            
            # データ型の自動検出
            job_config.autodetect = True
            
            # アップロード
            job = self.bq_client.load_table_from_dataframe(
                df, table_ref, job_config=job_config
            )
            job.result()  # 完了まで待機
            
            logger.info(f"BigQueryアップロード成功: {dataset_id}.{table_id}")
            return True
            
        except Exception as e:
            logger.error(f"BigQueryアップロードエラー: {e}")
            return False
    
    def query_bigquery(
        self,
        query: str,
        to_dataframe: bool = True
    ) -> Union[pd.DataFrame, List[Dict]]:
        """
        BigQueryでクエリを実行
        
        Args:
            query: SQLクエリ
            to_dataframe: DataFrameで返すか
        
        Returns:
            クエリ結果
        """
        try:
            query_job = self.bq_client.query(query)
            results = query_job.result()
            
            if to_dataframe:
                df = results.to_dataframe()
                logger.info(f"クエリ実行成功: {len(df)} 行取得")
                return df
            else:
                rows = [dict(row) for row in results]
                logger.info(f"クエリ実行成功: {len(rows)} 行取得")
                return rows
                
        except Exception as e:
            logger.error(f"クエリ実行エラー: {e}")
            return pd.DataFrame() if to_dataframe else []
    
    def create_external_table(
        self,
        dataset_id: str,
        table_id: str,
        gcs_uri_pattern: str,
        schema: Optional[List[bigquery.SchemaField]] = None,
        source_format: str = 'PARQUET'
    ) -> bool:
        """
        GCSファイルを参照する外部テーブルを作成
        
        Args:
            dataset_id: データセットID
            table_id: テーブルID
            gcs_uri_pattern: GCSのURIパターン (例: gs://bucket/path/*.parquet)
            schema: テーブルスキーマ
            source_format: ソースフォーマット
        
        Returns:
            bool: 成功/失敗
        """
        try:
            dataset_ref = self.bq_client.dataset(dataset_id)
            table_ref = dataset_ref.table(table_id)
            
            # 外部設定
            external_config = bigquery.ExternalConfig(source_format)
            external_config.source_uris = [gcs_uri_pattern]
            
            if schema:
                external_config.schema = schema
            else:
                external_config.autodetect = True
            
            # テーブル作成
            table = bigquery.Table(table_ref)
            table.external_data_configuration = external_config
            
            table = self.bq_client.create_table(table)
            
            logger.info(f"外部テーブル作成成功: {dataset_id}.{table_id}")
            return True
            
        except Exception as e:
            logger.error(f"外部テーブル作成エラー: {e}")
            return False
    
    def list_blobs(
        self,
        prefix: Optional[str] = None,
        delimiter: Optional[str] = None,
        max_results: int = 1000
    ) -> List[Dict[str, Any]]:
        """
        GCSオブジェクトのリストを取得
        
        Args:
            prefix: プレフィックス
            delimiter: デリミタ
            max_results: 最大取得数
        
        Returns:
            List[Dict]: オブジェクト情報のリスト
        """
        try:
            blobs = self.bucket.list_blobs(
                prefix=prefix,
                delimiter=delimiter,
                max_results=max_results
            )
            
            blob_list = []
            for blob in blobs:
                blob_list.append({
                    'name': blob.name,
                    'size': blob.size,
                    'updated': blob.updated,
                    'storage_class': blob.storage_class,
                    'content_type': blob.content_type,
                    'metadata': blob.metadata
                })
            
            logger.info(f"オブジェクト一覧取得: {len(blob_list)} 件")
            return blob_list
            
        except Exception as e:
            logger.error(f"リスト取得エラー: {e}")
            return []
    
    def delete_blob(self, blob_name: str) -> bool:
        """
        GCSオブジェクトを削除
        
        Args:
            blob_name: Blob名
        
        Returns:
            bool: 成功/失敗
        """
        try:
            blob = self.bucket.blob(blob_name)
            blob.delete()
            logger.info(f"削除成功: gs://{self.bucket_name}/{blob_name}")
            return True
            
        except Exception as e:
            logger.error(f"削除エラー: {e}")
            return False
    
    def copy_blob(
        self,
        source_blob_name: str,
        destination_blob_name: str,
        destination_bucket_name: Optional[str] = None
    ) -> bool:
        """
        GCSオブジェクトをコピー
        
        Args:
            source_blob_name: コピー元Blob名
            destination_blob_name: コピー先Blob名
            destination_bucket_name: コピー先バケット名
        
        Returns:
            bool: 成功/失敗
        """
        try:
            source_blob = self.bucket.blob(source_blob_name)
            
            if destination_bucket_name:
                destination_bucket = self.storage_client.bucket(destination_bucket_name)
            else:
                destination_bucket = self.bucket
            
            blob_copy = source_blob.copy_to(
                destination_bucket.blob(destination_blob_name)
            )
            
            logger.info(f"コピー成功: {source_blob_name} -> {destination_blob_name}")
            return True
            
        except Exception as e:
            logger.error(f"コピーエラー: {e}")
            return False
    
    def generate_signed_url(
        self,
        blob_name: str,
        expiration_minutes: int = 60
    ) -> Optional[str]:
        """
        署名付きURLを生成
        
        Args:
            blob_name: Blob名
            expiration_minutes: 有効期限（分）
        
        Returns:
            str: 署名付きURL
        """
        try:
            blob = self.bucket.blob(blob_name)
            
            url = blob.generate_signed_url(
                version="v4",
                expiration=timedelta(minutes=expiration_minutes),
                method="GET"
            )
            
            logger.info(f"署名付きURL生成: {blob_name}")
            return url
            
        except Exception as e:
            logger.error(f"URL生成エラー: {e}")
            return None
    
    def sync_local_to_gcs(
        self,
        local_dir: str,
        gcs_prefix: str = '',
        file_pattern: str = '*'
    ) -> int:
        """
        ローカルディレクトリをGCSに同期
        
        Args:
            local_dir: ローカルディレクトリ
            gcs_prefix: GCSプレフィックス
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
                gcs_path = f"{gcs_prefix}/{relative_path}" if gcs_prefix else str(relative_path)
                
                # ファイル拡張子に応じてアップロード
                if file_path.suffix in ['.csv', '.parquet', '.json']:
                    # DataFrameとして読み込んでアップロード
                    if file_path.suffix == '.csv':
                        df = pd.read_csv(file_path, index_col=0)
                        format = 'csv'
                    elif file_path.suffix == '.parquet':
                        df = pd.read_parquet(file_path)
                        format = 'parquet'
                    else:
                        df = pd.read_json(file_path)
                        format = 'json'
                    
                    success = self.upload_dataframe(df, gcs_path, format=format)
                else:
                    # その他のファイルは直接アップロード
                    try:
                        blob = self.bucket.blob(gcs_path)
                        blob.upload_from_filename(str(file_path))
                        success = True
                    except Exception as e:
                        logger.error(f"ファイルアップロードエラー: {e}")
                        success = False
                
                if success:
                    uploaded_count += 1
        
        logger.info(f"同期完了: {uploaded_count} ファイルアップロード")
        return uploaded_count
    
    def setup_looker_studio_connection(
        self,
        dataset_id: str,
        table_id: str
    ) -> Dict[str, str]:
        """
        Looker Studio接続のための情報を生成
        
        Args:
            dataset_id: データセットID
            table_id: テーブルID
        
        Returns:
            Dict: 接続情報
        """
        connection_info = {
            'project_id': self.project_id,
            'dataset_id': dataset_id,
            'table_id': table_id,
            'full_table_id': f"{self.project_id}.{dataset_id}.{table_id}",
            'looker_studio_url': f"https://lookerstudio.google.com/datasources/create?connectorId=AKfycbxk7u6FnLHM4hR0x0Nkw_NP5vFYH-VlI3azPbmTRoVZ5q5FVCM8qnfB5DfF2eOFog",
            'instructions': """
            Looker Studioでの接続手順:
            1. 上記URLにアクセス
            2. 「BigQuery」コネクタを選択
            3. プロジェクト、データセット、テーブルを選択
            4. 「接続」をクリック
            5. レポートの作成を開始
            """
        }
        
        logger.info(f"Looker Studio接続情報生成: {dataset_id}.{table_id}")
        return connection_info


def main():
    """メイン実行関数（テスト用）"""
    # 環境変数から認証情報のパスを取得
    # export GOOGLE_APPLICATION_CREDENTIALS="path/to/service-account-key.json"
    
    # GCSマネージャーの初期化
    gcs_manager = GCSDataManager(
        project_id='your-project-id',
        bucket_name='trading-data-bucket',
        location='asia-northeast1'
    )
    
    # テストデータの作成
    test_df = pd.DataFrame({
        'date': pd.date_range('2024-01-01', periods=100),
        'price': np.random.randn(100).cumsum() + 100,
        'volume': np.random.randint(1000, 10000, 100)
    })
    
    # GCSへのアップロード
    gcs_path = 'test_data/sample_data.parquet'
    success = gcs_manager.upload_dataframe(test_df, gcs_path, format='parquet')
    
    if success:
        print(f"GCSアップロード成功: {gcs_path}")
        
        # BigQueryへのアップロード
        success = gcs_manager.upload_to_bigquery(
            test_df,
            dataset_id='trading_data',
            table_id='test_table'
        )
        
        if success:
            print("BigQueryアップロード成功")
            
            # BigQueryクエリの実行
            query = """
            SELECT 
                DATE(date) as trading_date,
                AVG(price) as avg_price,
                SUM(volume) as total_volume
            FROM `trading_data.test_table`
            GROUP BY trading_date
            ORDER BY trading_date
            """
            
            result_df = gcs_manager.query_bigquery(query)
            print(f"クエリ結果: {len(result_df)} 行")
            print(result_df.head())


if __name__ == "__main__":
    main()