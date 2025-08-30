#!/usr/bin/env python3
"""
ローカルのFX/株式データをBigQueryにアップロードしてLooker Studioで可視化するためのツール
使用例:
    python upload_to_bigquery.py --type fx --project-id your-project --dataset trading_data
    python upload_to_bigquery.py --type stocks --create-views
"""

import argparse
import sys
import os
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime
import logging
from typing import List, Dict, Optional
import glob
from google.cloud import bigquery
from google.cloud import storage
from google.oauth2 import service_account
import json

# モジュールのインポート
sys.path.append(str(Path(__file__).parent))
from modules.fetch_data.gcs_data_manager import GCSDataManager

# ログ設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_arguments():
    """コマンドライン引数をパース"""
    parser = argparse.ArgumentParser(
        description='ローカルのデータをBigQueryにアップロードしてLooker Studioで可視化',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # FXデータをアップロード
  python upload_to_bigquery.py --type fx --project-id your-project-id
  
  # 株式データをアップロード
  python upload_to_bigquery.py --type stocks --project-id your-project-id
  
  # 両方アップロード
  python upload_to_bigquery.py --type all --project-id your-project-id
  
  # Looker Studio用のビューも作成
  python upload_to_bigquery.py --type fx --project-id your-project-id --create-views
  
  # 特定のディレクトリからアップロード
  python upload_to_bigquery.py --type fx --data-dir ~/my_data/fx
  
  # GCSも経由する（大容量データ用）
  python upload_to_bigquery.py --type fx --use-gcs --bucket-name my-bucket
        """
    )
    
    # データタイプ
    parser.add_argument(
        '--type',
        type=str,
        required=True,
        choices=['fx', 'stocks', 'all'],
        help='アップロードするデータタイプ'
    )
    
    # GCP設定
    parser.add_argument(
        '--project-id',
        type=str,
        required=True,
        help='GCPプロジェクトID'
    )
    parser.add_argument(
        '--dataset',
        type=str,
        default='trading_data',
        help='BigQueryデータセット名（デフォルト: trading_data）'
    )
    parser.add_argument(
        '--credentials',
        type=str,
        help='サービスアカウントキーのパス（省略時は環境変数から取得）'
    )
    
    # データソース
    parser.add_argument(
        '--data-dir',
        type=str,
        help='データディレクトリ（省略時はデフォルトパス）'
    )
    
    # GCS経由オプション
    parser.add_argument(
        '--use-gcs',
        action='store_true',
        help='GCS経由でアップロード（大容量データ用）'
    )
    parser.add_argument(
        '--bucket-name',
        type=str,
        help='GCSバケット名（--use-gcs時に必要）'
    )
    
    # Looker Studio設定
    parser.add_argument(
        '--create-views',
        action='store_true',
        help='Looker Studio用のビューを作成'
    )
    parser.add_argument(
        '--dashboard-template',
        action='store_true',
        help='ダッシュボードテンプレートのURLを表示'
    )
    
    # 処理オプション
    parser.add_argument(
        '--replace',
        action='store_true',
        help='既存のテーブルを置き換える（デフォルトは追加）'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='実際のアップロードは行わず、処理内容を表示'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='詳細なログを表示'
    )
    
    return parser.parse_args()


class BigQueryUploader:
    """BigQueryアップローダークラス"""
    
    def __init__(self, project_id: str, dataset_id: str, credentials_path: Optional[str] = None):
        """初期化"""
        self.project_id = project_id
        self.dataset_id = dataset_id
        
        # 認証設定
        if credentials_path:
            credentials = service_account.Credentials.from_service_account_file(
                credentials_path
            )
            self.client = bigquery.Client(
                project=project_id,
                credentials=credentials
            )
        else:
            self.client = bigquery.Client(project=project_id)
        
        # データセットの作成（存在しない場合）
        self._create_dataset_if_not_exists()
    
    def _create_dataset_if_not_exists(self):
        """データセットが存在しない場合は作成"""
        dataset_ref = self.client.dataset(self.dataset_id)
        try:
            self.client.get_dataset(dataset_ref)
            logger.info(f"既存のデータセットを使用: {self.dataset_id}")
        except:
            dataset = bigquery.Dataset(dataset_ref)
            dataset.location = "asia-northeast1"  # 東京リージョン
            dataset = self.client.create_dataset(dataset)
            logger.info(f"データセット作成: {self.dataset_id}")
    
    def upload_fx_data(self, data_dir: str, replace: bool = False) -> Dict[str, int]:
        """FXデータをアップロード"""
        fx_dir = Path(data_dir) / 'fx' if not data_dir.endswith('fx') else Path(data_dir)
        
        if not fx_dir.exists():
            logger.error(f"ディレクトリが存在しません: {fx_dir}")
            return {}
        
        results = {}
        all_data = []
        
        # Parquetファイルを優先、なければCSV
        patterns = ['*.parquet', '*.csv']
        files = []
        
        for pattern in patterns:
            files.extend(fx_dir.glob(pattern))
        
        logger.info(f"処理対象ファイル: {len(files)} 個")
        
        for file_path in files:
            try:
                logger.info(f"読み込み中: {file_path.name}")
                
                # データ読み込み
                if file_path.suffix == '.parquet':
                    df = pd.read_parquet(file_path)
                else:
                    df = pd.read_csv(file_path, index_col=0, parse_dates=True)
                
                # インデックスをカラムに変換
                if df.index.name:
                    df = df.reset_index()
                elif 'Date' not in df.columns and 'Datetime' not in df.columns:
                    df = df.reset_index()
                    df.rename(columns={'index': 'Date'}, inplace=True)
                
                # 通貨ペアの抽出（ファイル名から）
                pair = file_path.name.split('_')[0]
                if 'Pair' not in df.columns:
                    df['Pair'] = pair
                
                # データ型の最適化
                df = self._optimize_datatypes(df)
                
                all_data.append(df)
                
            except Exception as e:
                logger.error(f"ファイル読み込みエラー ({file_path.name}): {e}")
                continue
        
        if not all_data:
            logger.warning("アップロード可能なデータがありません")
            return results
        
        # データを結合
        combined_df = pd.concat(all_data, ignore_index=True)
        logger.info(f"結合データ: {len(combined_df)} 行")
        
        # BigQueryにアップロード
        table_id = f"{self.project_id}.{self.dataset_id}.fx_data"
        
        job_config = bigquery.LoadJobConfig()
        if replace:
            job_config.write_disposition = bigquery.WriteDisposition.WRITE_TRUNCATE
        else:
            job_config.write_disposition = bigquery.WriteDisposition.WRITE_APPEND
        
        job_config.autodetect = True
        
        try:
            job = self.client.load_table_from_dataframe(
                combined_df, table_id, job_config=job_config
            )
            job.result()
            
            table = self.client.get_table(table_id)
            logger.info(f"アップロード成功: {table_id}")
            logger.info(f"テーブル行数: {table.num_rows}")
            
            results['fx_data'] = len(combined_df)
            
        except Exception as e:
            logger.error(f"アップロードエラー: {e}")
        
        return results
    
    def upload_stock_data(self, data_dir: str, replace: bool = False) -> Dict[str, int]:
        """株式データをアップロード"""
        stocks_dir = Path(data_dir) / 'stocks' if not data_dir.endswith('stocks') else Path(data_dir)
        
        if not stocks_dir.exists():
            logger.error(f"ディレクトリが存在しません: {stocks_dir}")
            return {}
        
        results = {}
        all_data = []
        
        # データファイルを読み込み
        patterns = ['*.parquet', '*.csv']
        files = []
        
        for pattern in patterns:
            files.extend(stocks_dir.glob(pattern))
        
        # セクターパフォーマンスとファンダメンタルは別処理
        stock_files = [f for f in files if 'sector_performance' not in f.name 
                      and 'company_info' not in f.name 
                      and 'fundamentals' not in f.name]
        
        logger.info(f"処理対象ファイル: {len(stock_files)} 個")
        
        for file_path in stock_files:
            try:
                logger.info(f"読み込み中: {file_path.name}")
                
                if file_path.suffix == '.parquet':
                    df = pd.read_parquet(file_path)
                else:
                    df = pd.read_csv(file_path, index_col=0, parse_dates=True)
                
                # インデックスをカラムに変換
                if df.index.name:
                    df = df.reset_index()
                elif 'Date' not in df.columns and 'Datetime' not in df.columns:
                    df = df.reset_index()
                    df.rename(columns={'index': 'Date'}, inplace=True)
                
                # ティッカーの抽出
                ticker = file_path.name.split('_')[0]
                if 'Ticker' not in df.columns:
                    df['Ticker'] = ticker
                
                # データ型の最適化
                df = self._optimize_datatypes(df)
                
                all_data.append(df)
                
            except Exception as e:
                logger.error(f"ファイル読み込みエラー ({file_path.name}): {e}")
                continue
        
        if all_data:
            # データを結合してアップロード
            combined_df = pd.concat(all_data, ignore_index=True)
            logger.info(f"結合データ: {len(combined_df)} 行")
            
            table_id = f"{self.project_id}.{self.dataset_id}.stock_data"
            
            job_config = bigquery.LoadJobConfig()
            if replace:
                job_config.write_disposition = bigquery.WriteDisposition.WRITE_TRUNCATE
            else:
                job_config.write_disposition = bigquery.WriteDisposition.WRITE_APPEND
            
            job_config.autodetect = True
            
            try:
                job = self.client.load_table_from_dataframe(
                    combined_df, table_id, job_config=job_config
                )
                job.result()
                
                table = self.client.get_table(table_id)
                logger.info(f"アップロード成功: {table_id}")
                logger.info(f"テーブル行数: {table.num_rows}")
                
                results['stock_data'] = len(combined_df)
                
            except Exception as e:
                logger.error(f"アップロードエラー: {e}")
        
        return results
    
    def _optimize_datatypes(self, df: pd.DataFrame) -> pd.DataFrame:
        """データ型を最適化"""
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    df[col] = pd.to_datetime(df[col])
                except:
                    pass
            elif df[col].dtype in ['float64', 'int64']:
                # 数値型の最適化
                if df[col].dtype == 'int64':
                    if df[col].min() >= 0 and df[col].max() <= 255:
                        df[col] = df[col].astype('uint8')
                    elif df[col].min() >= -32768 and df[col].max() <= 32767:
                        df[col] = df[col].astype('int16')
                    elif df[col].min() >= -2147483648 and df[col].max() <= 2147483647:
                        df[col] = df[col].astype('int32')
                elif df[col].dtype == 'float64':
                    df[col] = df[col].astype('float32')
        
        return df
    
    def create_looker_views(self):
        """Looker Studio用のビューを作成"""
        views = []
        
        # FXデータ用ビュー
        fx_view_query = f"""
        CREATE OR REPLACE VIEW `{self.project_id}.{self.dataset_id}.fx_daily_view` AS
        SELECT
            PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING)) as date,
            Pair as currency_pair,
            Open as open_price,
            High as high_price,
            Low as low_price,
            Close as close_price,
            Volume as volume,
            (Close - Open) / Open * 100 as daily_return_pct,
            (High - Low) as daily_range,
            (High - Low) / Open * 100 as volatility_pct,
            AVG(Close) OVER (
                PARTITION BY Pair 
                ORDER BY PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING))
                ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
            ) as sma_20,
            AVG(Close) OVER (
                PARTITION BY Pair 
                ORDER BY PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING))
                ROWS BETWEEN 49 PRECEDING AND CURRENT ROW
            ) as sma_50,
            AVG(Close) OVER (
                PARTITION BY Pair 
                ORDER BY PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING))
                ROWS BETWEEN 199 PRECEDING AND CURRENT ROW
            ) as sma_200
        FROM `{self.project_id}.{self.dataset_id}.fx_data`
        WHERE Date IS NOT NULL
        """
        
        # 株式データ用ビュー
        stock_view_query = f"""
        CREATE OR REPLACE VIEW `{self.project_id}.{self.dataset_id}.stock_daily_view` AS
        SELECT
            PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING)) as date,
            Ticker as ticker,
            Open as open_price,
            High as high_price,
            Low as low_price,
            Close as close_price,
            Volume as volume,
            (Close - Open) / Open * 100 as daily_return_pct,
            (High - Low) as daily_range,
            (High - Low) / Open * 100 as volatility_pct,
            AVG(Close) OVER (
                PARTITION BY Ticker 
                ORDER BY PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING))
                ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
            ) as sma_20,
            AVG(Close) OVER (
                PARTITION BY Ticker 
                ORDER BY PARSE_DATETIME('%Y-%m-%d %H:%M:%S', CAST(Date AS STRING))
                ROWS BETWEEN 49 PRECEDING AND CURRENT ROW
            ) as sma_50,
            Volume * Close as dollar_volume
        FROM `{self.project_id}.{self.dataset_id}.stock_data`
        WHERE Date IS NOT NULL
        """
        
        # 統合ビュー（FXと株式の比較用）
        comparison_view_query = f"""
        CREATE OR REPLACE VIEW `{self.project_id}.{self.dataset_id}.market_comparison_view` AS
        SELECT
            'FX' as market_type,
            date,
            currency_pair as symbol,
            close_price,
            daily_return_pct,
            volatility_pct,
            sma_20,
            sma_50
        FROM `{self.project_id}.{self.dataset_id}.fx_daily_view`
        UNION ALL
        SELECT
            'Stock' as market_type,
            date,
            ticker as symbol,
            close_price,
            daily_return_pct,
            volatility_pct,
            sma_20,
            sma_50
        FROM `{self.project_id}.{self.dataset_id}.stock_daily_view`
        """
        
        # ビューを作成
        for query, view_name in [
            (fx_view_query, 'fx_daily_view'),
            (stock_view_query, 'stock_daily_view'),
            (comparison_view_query, 'market_comparison_view')
        ]:
            try:
                self.client.query(query).result()
                logger.info(f"ビュー作成成功: {view_name}")
                views.append(view_name)
            except Exception as e:
                logger.error(f"ビュー作成エラー ({view_name}): {e}")
        
        return views
    
    def get_looker_studio_urls(self) -> Dict[str, str]:
        """Looker StudioのURLを生成"""
        base_url = "https://lookerstudio.google.com/datasources/create"
        
        urls = {
            'connector_url': base_url,
            'fx_data_table': f"{self.project_id}.{self.dataset_id}.fx_data",
            'stock_data_table': f"{self.project_id}.{self.dataset_id}.stock_data",
            'fx_view': f"{self.project_id}.{self.dataset_id}.fx_daily_view",
            'stock_view': f"{self.project_id}.{self.dataset_id}.stock_daily_view",
            'comparison_view': f"{self.project_id}.{self.dataset_id}.market_comparison_view",
            'template_dashboard': "https://lookerstudio.google.com/reporting/create"
        }
        
        return urls


def main():
    """メイン実行関数"""
    args = parse_arguments()
    
    # 詳細ログの設定
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # GCS使用時のチェック
    if args.use_gcs and not args.bucket_name:
        logger.error("--use-gcsを指定した場合は--bucket-nameも必要です")
        sys.exit(1)
    
    # データディレクトリの決定
    if args.data_dir:
        base_dir = args.data_dir
    else:
        base_dir = '/Users/oharayousuke/trade/data'
    
    # BigQueryアップローダーの初期化
    try:
        uploader = BigQueryUploader(
            project_id=args.project_id,
            dataset_id=args.dataset,
            credentials_path=args.credentials
        )
    except Exception as e:
        logger.error(f"BigQuery接続エラー: {e}")
        logger.error("認証情報を確認してください")
        sys.exit(1)
    
    # ドライラン
    if args.dry_run:
        logger.info("=== ドライランモード ===")
        logger.info(f"プロジェクトID: {args.project_id}")
        logger.info(f"データセット: {args.dataset}")
        logger.info(f"データディレクトリ: {base_dir}")
        
        if args.type in ['fx', 'all']:
            fx_files = list(Path(base_dir).glob('fx/*.parquet')) + list(Path(base_dir).glob('fx/*.csv'))
            logger.info(f"FXファイル: {len(fx_files)} 個")
            for f in fx_files[:5]:
                logger.info(f"  - {f.name}")
        
        if args.type in ['stocks', 'all']:
            stock_files = list(Path(base_dir).glob('stocks/*.parquet')) + list(Path(base_dir).glob('stocks/*.csv'))
            logger.info(f"株式ファイル: {len(stock_files)} 個")
            for f in stock_files[:5]:
                logger.info(f"  - {f.name}")
        
        sys.exit(0)
    
    # データのアップロード
    results = {}
    
    logger.info("="*50)
    logger.info("BigQueryへのアップロード開始")
    logger.info("="*50)
    
    if args.type in ['fx', 'all']:
        logger.info("\nFXデータのアップロード中...")
        fx_results = uploader.upload_fx_data(base_dir, replace=args.replace)
        results.update(fx_results)
    
    if args.type in ['stocks', 'all']:
        logger.info("\n株式データのアップロード中...")
        stock_results = uploader.upload_stock_data(base_dir, replace=args.replace)
        results.update(stock_results)
    
    # Looker Studio用ビューの作成
    if args.create_views:
        logger.info("\n="*50)
        logger.info("Looker Studio用ビューの作成")
        logger.info("="*50)
        
        views = uploader.create_looker_views()
        logger.info(f"作成されたビュー: {', '.join(views)}")
    
    # 結果サマリー
    logger.info("\n="*50)
    logger.info("アップロード完了サマリー")
    logger.info("="*50)
    
    for table, count in results.items():
        logger.info(f"{table}: {count:,} 行")
    
    # Looker Studio接続情報
    logger.info("\n="*50)
    logger.info("Looker Studio接続情報")
    logger.info("="*50)
    
    urls = uploader.get_looker_studio_urls()
    
    logger.info("\n1. Looker Studioにアクセス:")
    logger.info(f"   {urls['connector_url']}")
    
    logger.info("\n2. BigQueryコネクタを選択して以下のテーブルに接続:")
    logger.info(f"   - FXデータ: {urls['fx_data_table']}")
    logger.info(f"   - 株式データ: {urls['stock_data_table']}")
    
    if args.create_views:
        logger.info("\n3. または以下のビューに接続（推奨）:")
        logger.info(f"   - FX日次ビュー: {urls['fx_view']}")
        logger.info(f"   - 株式日次ビュー: {urls['stock_view']}")
        logger.info(f"   - 市場比較ビュー: {urls['comparison_view']}")
    
    # ダッシュボードテンプレート
    if args.dashboard_template:
        logger.info("\n="*50)
        logger.info("ダッシュボードテンプレート")
        logger.info("="*50)
        
        logger.info("\n推奨チャート設定:")
        logger.info("1. 時系列チャート: 日付 × 終値（通貨ペア/ティッカー別）")
        logger.info("2. ローソク足: 日付 × OHLC")
        logger.info("3. ボラティリティヒートマップ: 通貨ペア/ティッカー × ボラティリティ")
        logger.info("4. 相関マトリックス: シンボル間の相関")
        logger.info("5. パフォーマンス表: 期間別リターン")
        logger.info("6. 移動平均線: SMA20, SMA50, SMA200の比較")
        
        logger.info(f"\nダッシュボード作成: {urls['template_dashboard']}")
    
    logger.info("\n処理完了")


if __name__ == "__main__":
    main()