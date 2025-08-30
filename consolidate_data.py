#!/usr/bin/env python3
"""
データ統合ツール
同じ通貨ペア/銘柄の複数ファイルを1つのファイルにまとめる
使用例:
    python consolidate_data.py --type fx --output-format parquet
    python consolidate_data.py --type stocks --remove-duplicates
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime
import logging
from typing import List, Dict, Optional, Tuple
import glob
import re

# ログ設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_arguments():
    """コマンドライン引数をパース"""
    parser = argparse.ArgumentParser(
        description='複数のデータファイルを統合して1つのファイルにまとめます',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # FXデータを統合
  python consolidate_data.py --type fx
  
  # 株式データを統合
  python consolidate_data.py --type stocks
  
  # 両方統合
  python consolidate_data.py --type all
  
  # CSV形式で出力
  python consolidate_data.py --type fx --output-format csv
  
  # 重複を削除して統合
  python consolidate_data.py --type fx --remove-duplicates
  
  # 元ファイルを保持（デフォルトはバックアップ後削除）
  python consolidate_data.py --type fx --keep-original
  
  # カスタムディレクトリを指定
  python consolidate_data.py --type fx --data-dir ~/my_data
        """
    )
    
    # データタイプ
    parser.add_argument(
        '--type',
        type=str,
        required=True,
        choices=['fx', 'stocks', 'all'],
        help='統合するデータタイプ'
    )
    
    # ディレクトリ
    parser.add_argument(
        '--data-dir',
        type=str,
        default='/Users/oharayousuke/trade/data',
        help='データディレクトリ（デフォルト: /Users/oharayousuke/trade/data）'
    )
    
    # 出力形式
    parser.add_argument(
        '--output-format',
        type=str,
        default='both',
        choices=['csv', 'parquet', 'both'],
        help='出力形式（デフォルト: both）'
    )
    
    # 統合オプション
    parser.add_argument(
        '--remove-duplicates',
        action='store_true',
        help='重複行を削除'
    )
    parser.add_argument(
        '--sort-by-date',
        action='store_true',
        default=True,
        help='日付順でソート（デフォルト: True）'
    )
    parser.add_argument(
        '--keep-original',
        action='store_true',
        help='元ファイルを保持（デフォルトはバックアップ後削除）'
    )
    
    # バックアップ
    parser.add_argument(
        '--backup-dir',
        type=str,
        help='バックアップディレクトリ（省略時は同じディレクトリに.backupフォルダ作成）'
    )
    
    # 詳細設定
    parser.add_argument(
        '--min-files',
        type=int,
        default=2,
        help='統合する最小ファイル数（デフォルト: 2）'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='実際の統合は行わず、処理内容を表示'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='詳細なログを表示'
    )
    
    return parser.parse_args()


class DataConsolidator:
    """データ統合クラス"""
    
    def __init__(self, data_dir: str, backup_dir: Optional[str] = None):
        """初期化"""
        self.data_dir = Path(data_dir)
        
        # バックアップディレクトリの設定
        if backup_dir:
            self.backup_dir = Path(backup_dir)
        else:
            self.backup_dir = self.data_dir / '.backup'
        
        # バックアップディレクトリの作成
        self.backup_dir.mkdir(parents=True, exist_ok=True)
    
    def group_files_by_symbol(self, files: List[Path]) -> Dict[str, List[Path]]:
        """ファイルをシンボル（通貨ペア/ティッカー）ごとにグループ化"""
        groups = {}
        
        for file_path in files:
            # ファイル名からシンボルを抽出
            # 例: EURUSD_1d_20240830_143022.parquet -> EURUSD
            # 例: AAPL_1d_20240830_150122.csv -> AAPL
            match = re.match(r'^([A-Z0-9_]+?)_', file_path.name)
            
            if match:
                symbol = match.group(1)
                if symbol not in groups:
                    groups[symbol] = []
                groups[symbol].append(file_path)
        
        return groups
    
    def consolidate_fx_data(
        self,
        min_files: int = 2,
        remove_duplicates: bool = False,
        sort_by_date: bool = True
    ) -> Dict[str, pd.DataFrame]:
        """FXデータを統合"""
        fx_dir = self.data_dir / 'fx'
        
        if not fx_dir.exists():
            logger.error(f"ディレクトリが存在しません: {fx_dir}")
            return {}
        
        # Parquetファイルを優先、なければCSV
        all_files = list(fx_dir.glob('*.parquet')) + list(fx_dir.glob('*.csv'))
        
        # シンボルごとにグループ化
        file_groups = self.group_files_by_symbol(all_files)
        
        consolidated_data = {}
        
        for symbol, files in file_groups.items():
            if len(files) < min_files:
                logger.info(f"{symbol}: ファイル数が{min_files}未満のためスキップ ({len(files)}個)")
                continue
            
            logger.info(f"\n{symbol}: {len(files)}個のファイルを統合中...")
            
            # データを読み込み
            dataframes = []
            for file_path in sorted(files):
                try:
                    if file_path.suffix == '.parquet':
                        df = pd.read_parquet(file_path)
                    else:
                        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
                    
                    # Pairカラムがない場合は追加
                    if 'Pair' not in df.columns:
                        df['Pair'] = symbol
                    
                    dataframes.append(df)
                    logger.debug(f"  読み込み: {file_path.name} ({len(df)}行)")
                    
                except Exception as e:
                    logger.error(f"  エラー: {file_path.name} - {e}")
                    continue
            
            if not dataframes:
                continue
            
            # データを結合
            consolidated_df = pd.concat(dataframes, ignore_index=False)
            
            # インデックスをリセット（日付インデックスの場合）
            if isinstance(consolidated_df.index, pd.DatetimeIndex):
                consolidated_df = consolidated_df.reset_index()
                if 'index' in consolidated_df.columns:
                    consolidated_df.rename(columns={'index': 'Date'}, inplace=True)
            
            # 重複削除
            if remove_duplicates:
                before_count = len(consolidated_df)
                
                # 日付とOHLCVが同じ行を重複とみなす
                duplicate_cols = ['Date', 'Open', 'High', 'Low', 'Close']
                duplicate_cols = [col for col in duplicate_cols if col in consolidated_df.columns]
                
                consolidated_df = consolidated_df.drop_duplicates(subset=duplicate_cols)
                after_count = len(consolidated_df)
                
                if before_count > after_count:
                    logger.info(f"  重複削除: {before_count - after_count}行")
            
            # 日付順でソート
            if sort_by_date and 'Date' in consolidated_df.columns:
                consolidated_df = consolidated_df.sort_values('Date')
            
            consolidated_data[symbol] = consolidated_df
            
            logger.info(f"  統合完了: {len(consolidated_df)}行")
            
            # 元ファイルをバックアップ
            for file_path in files:
                backup_path = self.backup_dir / file_path.name
                file_path.rename(backup_path)
                logger.debug(f"  バックアップ: {file_path.name} -> {backup_path}")
        
        return consolidated_data
    
    def consolidate_stock_data(
        self,
        min_files: int = 2,
        remove_duplicates: bool = False,
        sort_by_date: bool = True
    ) -> Dict[str, pd.DataFrame]:
        """株式データを統合"""
        stocks_dir = self.data_dir / 'stocks'
        
        if not stocks_dir.exists():
            logger.error(f"ディレクトリが存在しません: {stocks_dir}")
            return {}
        
        # データファイルを取得（企業情報やファンダメンタルは除外）
        all_files = []
        for pattern in ['*.parquet', '*.csv']:
            files = stocks_dir.glob(pattern)
            all_files.extend([
                f for f in files 
                if 'company_info' not in f.name 
                and 'fundamentals' not in f.name
                and 'sector_performance' not in f.name
            ])
        
        # シンボルごとにグループ化
        file_groups = self.group_files_by_symbol(all_files)
        
        consolidated_data = {}
        
        for symbol, files in file_groups.items():
            if len(files) < min_files:
                logger.info(f"{symbol}: ファイル数が{min_files}未満のためスキップ ({len(files)}個)")
                continue
            
            logger.info(f"\n{symbol}: {len(files)}個のファイルを統合中...")
            
            # データを読み込み
            dataframes = []
            for file_path in sorted(files):
                try:
                    if file_path.suffix == '.parquet':
                        df = pd.read_parquet(file_path)
                    else:
                        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
                    
                    # Tickerカラムがない場合は追加
                    if 'Ticker' not in df.columns:
                        df['Ticker'] = symbol
                    
                    dataframes.append(df)
                    logger.debug(f"  読み込み: {file_path.name} ({len(df)}行)")
                    
                except Exception as e:
                    logger.error(f"  エラー: {file_path.name} - {e}")
                    continue
            
            if not dataframes:
                continue
            
            # データを結合
            consolidated_df = pd.concat(dataframes, ignore_index=False)
            
            # インデックスをリセット
            if isinstance(consolidated_df.index, pd.DatetimeIndex):
                consolidated_df = consolidated_df.reset_index()
                if 'index' in consolidated_df.columns:
                    consolidated_df.rename(columns={'index': 'Date'}, inplace=True)
            
            # 重複削除
            if remove_duplicates:
                before_count = len(consolidated_df)
                
                duplicate_cols = ['Date', 'Open', 'High', 'Low', 'Close']
                duplicate_cols = [col for col in duplicate_cols if col in consolidated_df.columns]
                
                consolidated_df = consolidated_df.drop_duplicates(subset=duplicate_cols)
                after_count = len(consolidated_df)
                
                if before_count > after_count:
                    logger.info(f"  重複削除: {before_count - after_count}行")
            
            # 日付順でソート
            if sort_by_date and 'Date' in consolidated_df.columns:
                consolidated_df = consolidated_df.sort_values('Date')
            
            consolidated_data[symbol] = consolidated_df
            
            logger.info(f"  統合完了: {len(consolidated_df)}行")
            
            # 元ファイルをバックアップ
            for file_path in files:
                backup_path = self.backup_dir / file_path.name
                file_path.rename(backup_path)
                logger.debug(f"  バックアップ: {file_path.name} -> {backup_path}")
        
        return consolidated_data
    
    def save_consolidated_data(
        self,
        consolidated_data: Dict[str, pd.DataFrame],
        data_type: str,
        output_format: str = 'both'
    ) -> List[str]:
        """統合データを保存"""
        saved_files = []
        
        # 保存先ディレクトリ
        if data_type == 'fx':
            save_dir = self.data_dir / 'fx'
        else:
            save_dir = self.data_dir / 'stocks'
        
        save_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d')
        
        for symbol, df in consolidated_data.items():
            # データの期間を取得
            if 'Date' in df.columns:
                date_col = pd.to_datetime(df['Date'])
                start_date = date_col.min().strftime('%Y%m%d')
                end_date = date_col.max().strftime('%Y%m%d')
                date_range = f"{start_date}_{end_date}"
            else:
                date_range = timestamp
            
            base_filename = f"{symbol}_consolidated_{date_range}"
            
            # CSV形式で保存
            if output_format in ['csv', 'both']:
                csv_path = save_dir / f"{base_filename}.csv"
                df.to_csv(csv_path, index=False)
                saved_files.append(str(csv_path))
                logger.info(f"CSV保存: {csv_path}")
            
            # Parquet形式で保存
            if output_format in ['parquet', 'both']:
                parquet_path = save_dir / f"{base_filename}.parquet"
                df.to_parquet(parquet_path, index=False)
                saved_files.append(str(parquet_path))
                logger.info(f"Parquet保存: {parquet_path}")
        
        return saved_files
    
    def restore_from_backup(self, data_type: str):
        """バックアップから復元"""
        if data_type == 'fx':
            restore_dir = self.data_dir / 'fx'
        else:
            restore_dir = self.data_dir / 'stocks'
        
        backup_files = list(self.backup_dir.glob('*'))
        
        restored_count = 0
        for backup_file in backup_files:
            if backup_file.is_file():
                restore_path = restore_dir / backup_file.name
                backup_file.rename(restore_path)
                restored_count += 1
                logger.info(f"復元: {backup_file.name}")
        
        logger.info(f"復元完了: {restored_count}個のファイル")


def main():
    """メイン実行関数"""
    args = parse_arguments()
    
    # 詳細ログの設定
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # データ統合器の初期化
    consolidator = DataConsolidator(
        data_dir=args.data_dir,
        backup_dir=args.backup_dir
    )
    
    # ドライラン
    if args.dry_run:
        logger.info("=== ドライランモード ===")
        logger.info(f"データディレクトリ: {args.data_dir}")
        logger.info(f"バックアップディレクトリ: {consolidator.backup_dir}")
        
        if args.type in ['fx', 'all']:
            fx_dir = Path(args.data_dir) / 'fx'
            if fx_dir.exists():
                files = list(fx_dir.glob('*.parquet')) + list(fx_dir.glob('*.csv'))
                file_groups = consolidator.group_files_by_symbol(files)
                
                logger.info(f"\nFXデータ:")
                for symbol, files in file_groups.items():
                    logger.info(f"  {symbol}: {len(files)}個のファイル")
                    if args.verbose:
                        for f in files[:3]:
                            logger.info(f"    - {f.name}")
        
        if args.type in ['stocks', 'all']:
            stocks_dir = Path(args.data_dir) / 'stocks'
            if stocks_dir.exists():
                files = [
                    f for f in stocks_dir.glob('*.parquet')
                    if 'company_info' not in f.name and 'fundamentals' not in f.name
                ] + [
                    f for f in stocks_dir.glob('*.csv')
                    if 'company_info' not in f.name and 'fundamentals' not in f.name
                ]
                file_groups = consolidator.group_files_by_symbol(files)
                
                logger.info(f"\n株式データ:")
                for symbol, files in file_groups.items():
                    logger.info(f"  {symbol}: {len(files)}個のファイル")
                    if args.verbose:
                        for f in files[:3]:
                            logger.info(f"    - {f.name}")
        
        sys.exit(0)
    
    # 統合処理の実行
    all_saved_files = []
    
    logger.info("="*50)
    logger.info("データ統合開始")
    logger.info("="*50)
    
    # FXデータの統合
    if args.type in ['fx', 'all']:
        logger.info("\nFXデータの統合...")
        fx_consolidated = consolidator.consolidate_fx_data(
            min_files=args.min_files,
            remove_duplicates=args.remove_duplicates,
            sort_by_date=args.sort_by_date
        )
        
        if fx_consolidated:
            saved_files = consolidator.save_consolidated_data(
                fx_consolidated,
                'fx',
                args.output_format
            )
            all_saved_files.extend(saved_files)
            
            # 統計情報の表示
            logger.info("\nFX統合結果:")
            for symbol, df in fx_consolidated.items():
                logger.info(f"  {symbol}:")
                logger.info(f"    行数: {len(df)}")
                if 'Date' in df.columns:
                    logger.info(f"    期間: {df['Date'].min()} ~ {df['Date'].max()}")
                if 'Close' in df.columns:
                    logger.info(f"    終値範囲: {df['Close'].min():.4f} ~ {df['Close'].max():.4f}")
        else:
            logger.warning("統合可能なFXデータがありません")
    
    # 株式データの統合
    if args.type in ['stocks', 'all']:
        logger.info("\n株式データの統合...")
        stock_consolidated = consolidator.consolidate_stock_data(
            min_files=args.min_files,
            remove_duplicates=args.remove_duplicates,
            sort_by_date=args.sort_by_date
        )
        
        if stock_consolidated:
            saved_files = consolidator.save_consolidated_data(
                stock_consolidated,
                'stocks',
                args.output_format
            )
            all_saved_files.extend(saved_files)
            
            # 統計情報の表示
            logger.info("\n株式統合結果:")
            for symbol, df in stock_consolidated.items():
                logger.info(f"  {symbol}:")
                logger.info(f"    行数: {len(df)}")
                if 'Date' in df.columns:
                    logger.info(f"    期間: {df['Date'].min()} ~ {df['Date'].max()}")
                if 'Close' in df.columns:
                    logger.info(f"    終値範囲: {df['Close'].min():.2f} ~ {df['Close'].max():.2f}")
        else:
            logger.warning("統合可能な株式データがありません")
    
    # 結果サマリー
    logger.info("\n="*50)
    logger.info("統合完了サマリー")
    logger.info("="*50)
    
    if all_saved_files:
        logger.info(f"\n保存ファイル数: {len(all_saved_files)}")
        for file_path in all_saved_files:
            logger.info(f"  - {Path(file_path).name}")
        
        logger.info(f"\nバックアップ先: {consolidator.backup_dir}")
        
        if not args.keep_original:
            logger.info("元ファイルはバックアップディレクトリに移動されました")
            logger.info("復元するには以下を実行:")
            logger.info(f"  python consolidate_data.py --restore --type {args.type}")
    else:
        logger.warning("統合されたファイルはありません")
    
    logger.info("\n処理完了")


if __name__ == "__main__":
    main()