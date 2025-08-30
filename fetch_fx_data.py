#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FXデータ取得コマンドラインツール
使用例:
    python fetch_fx_data.py --pairs EURUSD USDJPY --start 2024-01-01 --end 2024-12-31
    python fetch_fx_data.py --all --start 2024-01-01 --interval 1h
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path
import logging
from typing import List, Optional

# モジュールのインポート
sys.path.append(str(Path(__file__).parent))
from modules.fetch_data.fx_data_fetcher import FXDataFetcher

# ログ設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_arguments():
    """コマンドライン引数をパース"""
    parser = argparse.ArgumentParser(
        description='FXデータを取得してローカルに保存します',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # 特定の通貨ペアを取得
  python fetch_fx_data.py --pairs EURUSD USDJPY --start 2024-01-01 --end 2024-12-31
  
  # 全ての主要通貨ペアを取得
  python fetch_fx_data.py --all --start 2024-01-01
  
  # 1時間足データを取得
  python fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --interval 1h
  
  # テクニカル指標付きで保存
  python fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --indicators
  
  # CSVとParquet両方で保存
  python fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --format both
        """
    )
    
    # 通貨ペア指定
    pair_group = parser.add_mutually_exclusive_group(required=True)
    pair_group.add_argument(
        '--pairs',
        nargs='+',
        help='取得する通貨ペア（例: EURUSD USDJPY GBPUSD）'
    )
    pair_group.add_argument(
        '--all',
        action='store_true',
        help='全ての主要通貨ペアを取得'
    )
    
    # 日付範囲
    parser.add_argument(
        '--start',
        type=str,
        required=True,
        help='開始日（YYYY-MM-DD形式）'
    )
    parser.add_argument(
        '--end',
        type=str,
        help='終了日（YYYY-MM-DD形式）。指定しない場合は今日まで'
    )
    
    # データ取得間隔
    parser.add_argument(
        '--interval',
        type=str,
        default='1d',
        choices=['1m', '2m', '5m', '15m', '30m', '60m', '90m', '1h', '1d', '5d', '1wk', '1mo', '3mo'],
        help='データ取得間隔（デフォルト: 1d）'
    )
    
    # 保存形式
    parser.add_argument(
        '--format',
        type=str,
        default='parquet',
        choices=['csv', 'parquet', 'both'],
        help='保存形式（デフォルト: parquet）'
    )
    
    # テクニカル指標
    parser.add_argument(
        '--indicators',
        action='store_true',
        help='テクニカル指標を計算して保存'
    )
    
    # 出力ディレクトリ
    parser.add_argument(
        '--output-dir',
        type=str,
        default='/Users/oharayousuke/trade/data/fx',
        help='出力ディレクトリ（デフォルト: /Users/oharayousuke/trade/data/fx）'
    )
    
    # リアルタイムレート
    parser.add_argument(
        '--realtime',
        action='store_true',
        help='リアルタイムレートも取得'
    )
    
    # 詳細ログ
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='詳細なログを表示'
    )
    
    return parser.parse_args()


def validate_date(date_str: str) -> bool:
    """日付形式の検証"""
    try:
        datetime.strptime(date_str, '%Y-%m-%d')
        return True
    except ValueError:
        return False


def main():
    """メイン実行関数"""
    args = parse_arguments()
    
    # 詳細ログの設定
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # 日付の検証
    if not validate_date(args.start):
        logger.error(f"開始日の形式が正しくありません: {args.start}")
        sys.exit(1)
    
    if args.end and not validate_date(args.end):
        logger.error(f"終了日の形式が正しくありません: {args.end}")
        sys.exit(1)
    
    # 終了日のデフォルト設定
    if not args.end:
        args.end = datetime.now().strftime('%Y-%m-%d')
        logger.info(f"終了日を今日に設定: {args.end}")
    
    # FXデータフェッチャーの初期化
    fetcher = FXDataFetcher(data_dir=args.output_dir)
    
    # 通貨ペアの決定
    if args.all:
        pairs = fetcher.major_pairs
        logger.info(f"全ての主要通貨ペアを取得: {', '.join(pairs)}")
    else:
        pairs = args.pairs
        logger.info(f"指定された通貨ペアを取得: {', '.join(pairs)}")
    
    # データ取得の実行
    logger.info(f"データ取得期間: {args.start} から {args.end}")
    logger.info(f"データ間隔: {args.interval}")
    
    successful_pairs = []
    failed_pairs = []
    
    for pair in pairs:
        try:
            logger.info(f"\n{'='*50}")
            logger.info(f"取得中: {pair}")
            logger.info(f"{'='*50}")
            
            # データ取得
            data = fetcher.fetch_yahoo_finance_data(
                pair=pair,
                start_date=args.start,
                end_date=args.end,
                interval=args.interval
            )
            
            if data.empty:
                logger.warning(f"{pair}: データが取得できませんでした")
                failed_pairs.append(pair)
                continue
            
            logger.info(f"{pair}: {len(data)} レコード取得")
            
            # テクニカル指標の計算
            if args.indicators:
                logger.info(f"{pair}: テクニカル指標を計算中...")
                data = fetcher.calculate_technical_indicators(data)
                data_type = f'{args.interval}_with_indicators'
            else:
                data_type = args.interval
            
            # データの保存
            saved_files = []
            
            if args.format in ['csv', 'both']:
                filepath = fetcher.save_to_csv(data, pair, data_type)
                saved_files.append(filepath)
                logger.info(f"{pair}: CSV保存完了 - {filepath}")
            
            if args.format in ['parquet', 'both']:
                filepath = fetcher.save_to_parquet(data, pair, data_type)
                saved_files.append(filepath)
                logger.info(f"{pair}: Parquet保存完了 - {filepath}")
            
            successful_pairs.append(pair)
            
            # データサマリーの表示
            logger.info(f"\n{pair} データサマリー:")
            logger.info(f"  期間: {data.index[0]} から {data.index[-1]}")
            logger.info(f"  レコード数: {len(data)}")
            logger.info(f"  最高値: {data['High'].max():.4f}")
            logger.info(f"  最安値: {data['Low'].min():.4f}")
            logger.info(f"  平均終値: {data['Close'].mean():.4f}")
            
            if args.indicators:
                if 'RSI' in data.columns:
                    logger.info(f"  現在のRSI: {data['RSI'].iloc[-1]:.2f}")
                if 'MACD' in data.columns:
                    logger.info(f"  現在のMACD: {data['MACD'].iloc[-1]:.4f}")
            
        except Exception as e:
            logger.error(f"{pair}: エラーが発生しました - {e}")
            failed_pairs.append(pair)
            continue
    
    # リアルタイムレートの取得
    if args.realtime:
        logger.info(f"\n{'='*50}")
        logger.info("リアルタイムレート取得中...")
        logger.info(f"{'='*50}")
        
        try:
            realtime_rates = fetcher.fetch_realtime_rates()
            
            if realtime_rates:
                logger.info("\n現在の為替レート:")
                for pair, rate in realtime_rates.items():
                    logger.info(f"  {pair}: {rate:.4f}")
            else:
                logger.warning("リアルタイムレートを取得できませんでした")
        except Exception as e:
            logger.error(f"リアルタイムレート取得エラー: {e}")
    
    # 結果サマリー
    logger.info(f"\n{'='*50}")
    logger.info("処理完了サマリー")
    logger.info(f"{'='*50}")
    logger.info(f"成功: {len(successful_pairs)} ペア")
    if successful_pairs:
        logger.info(f"  {', '.join(successful_pairs)}")
    
    if failed_pairs:
        logger.warning(f"失敗: {len(failed_pairs)} ペア")
        logger.warning(f"  {', '.join(failed_pairs)}")
    
    logger.info(f"\nデータ保存先: {args.output_dir}")
    
    # 終了コード
    if failed_pairs and not successful_pairs:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()