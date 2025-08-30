#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
株式データ取得コマンドラインツール
使用例:
    python fetch_stock_data.py --tickers AAPL MSFT --start 2024-01-01 --end 2024-12-31
    python fetch_stock_data.py --jp-stocks --start 2024-01-01
    python fetch_stock_data.py --us-stocks --start 2024-01-01 --fundamentals
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path
import logging
from typing import List, Optional
import json

# モジュールのインポート
sys.path.append(str(Path(__file__).parent))
from modules.fetch_data.stock_data_fetcher import StockDataFetcher

# ログ設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_arguments():
    """コマンドライン引数をパース"""
    parser = argparse.ArgumentParser(
        description='株式データを取得してローカルに保存します',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # 特定の銘柄を取得
  python fetch_stock_data.py --tickers AAPL MSFT GOOGL --start 2024-01-01 --end 2024-12-31
  
  # 日本株の主要銘柄を取得
  python fetch_stock_data.py --jp-stocks --start 2024-01-01
  
  # 米国株の主要銘柄を取得
  python fetch_stock_data.py --us-stocks --start 2024-01-01
  
  # インデックスを取得
  python fetch_stock_data.py --indices --start 2024-01-01
  
  # 企業情報と財務データも取得
  python fetch_stock_data.py --tickers AAPL --start 2024-01-01 --fundamentals
  
  # セクター別パフォーマンスを取得
  python fetch_stock_data.py --sector-performance
  
  # 1時間足データを取得
  python fetch_stock_data.py --tickers AAPL --start 2024-01-01 --interval 1h
        """
    )
    
    # 銘柄指定
    ticker_group = parser.add_mutually_exclusive_group(required=True)
    ticker_group.add_argument(
        '--tickers',
        nargs='+',
        help='取得するティッカーシンボル（例: AAPL MSFT GOOGL）'
    )
    ticker_group.add_argument(
        '--jp-stocks',
        action='store_true',
        help='日本株の主要銘柄を取得'
    )
    ticker_group.add_argument(
        '--us-stocks',
        action='store_true',
        help='米国株の主要銘柄を取得'
    )
    ticker_group.add_argument(
        '--indices',
        action='store_true',
        help='主要インデックスを取得（S&P500, NASDAQ, 日経平均など）'
    )
    ticker_group.add_argument(
        '--sector-performance',
        action='store_true',
        help='セクター別パフォーマンスのみを取得'
    )
    
    # 日付範囲
    parser.add_argument(
        '--start',
        type=str,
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
    
    # ファンダメンタルデータ
    parser.add_argument(
        '--fundamentals',
        action='store_true',
        help='企業情報、財務諸表、ファンダメンタル指標も取得'
    )
    
    # オプションデータ
    parser.add_argument(
        '--options',
        action='store_true',
        help='オプションチェーンデータも取得'
    )
    
    # 保存形式
    parser.add_argument(
        '--format',
        type=str,
        default='parquet',
        choices=['csv', 'parquet', 'both'],
        help='保存形式（デフォルト: parquet）'
    )
    
    # 出力ディレクトリ
    parser.add_argument(
        '--output-dir',
        type=str,
        default='/Users/oharayousuke/trade/data/stocks',
        help='出力ディレクトリ（デフォルト: /Users/oharayousuke/trade/data/stocks）'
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


def save_json_data(data: dict, filepath: str):
    """JSONデータを保存"""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def main():
    """メイン実行関数"""
    args = parse_arguments()
    
    # 詳細ログの設定
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # セクターパフォーマンスのみの場合
    if args.sector_performance:
        fetcher = StockDataFetcher(data_dir=args.output_dir)
        logger.info("セクター別パフォーマンスを取得中...")
        
        try:
            sector_perf = fetcher.fetch_sector_performance()
            
            if not sector_perf.empty:
                # 保存
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                
                if args.format in ['csv', 'both']:
                    filepath = f"{args.output_dir}/sector_performance_{timestamp}.csv"
                    sector_perf.to_csv(filepath, index=False)
                    logger.info(f"CSV保存完了: {filepath}")
                
                if args.format in ['parquet', 'both']:
                    filepath = f"{args.output_dir}/sector_performance_{timestamp}.parquet"
                    sector_perf.to_parquet(filepath, index=False)
                    logger.info(f"Parquet保存完了: {filepath}")
                
                # 結果表示
                logger.info("\nセクター別パフォーマンス:")
                print(sector_perf.to_string())
            else:
                logger.error("セクターパフォーマンスを取得できませんでした")
                sys.exit(1)
        except Exception as e:
            logger.error(f"エラー: {e}")
            sys.exit(1)
        
        sys.exit(0)
    
    # 日付の検証（セクターパフォーマンス以外は必須）
    if not args.start:
        logger.error("開始日を指定してください（--start YYYY-MM-DD）")
        sys.exit(1)
    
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
    
    # StockDataFetcherの初期化
    fetcher = StockDataFetcher(data_dir=args.output_dir)
    
    # ティッカーの決定
    tickers = []
    if args.jp_stocks:
        tickers = list(fetcher.jp_stocks.values())
        logger.info(f"日本株の主要銘柄を取得: {', '.join(tickers)}")
    elif args.us_stocks:
        tickers = list(fetcher.us_stocks.values())
        logger.info(f"米国株の主要銘柄を取得: {', '.join(tickers)}")
    elif args.indices:
        tickers = list(fetcher.indices.values())
        logger.info(f"主要インデックスを取得: {', '.join(tickers)}")
    else:
        tickers = args.tickers
        logger.info(f"指定された銘柄を取得: {', '.join(tickers)}")
    
    # データ取得の実行
    logger.info(f"データ取得期間: {args.start} から {args.end}")
    logger.info(f"データ間隔: {args.interval}")
    
    successful_tickers = []
    failed_tickers = []
    
    for ticker in tickers:
        try:
            logger.info(f"\n{'='*50}")
            logger.info(f"取得中: {ticker}")
            logger.info(f"{'='*50}")
            
            # 価格データ取得
            data = fetcher.fetch_stock_data(
                ticker=ticker,
                start_date=args.start,
                end_date=args.end,
                interval=args.interval
            )
            
            if data.empty:
                logger.warning(f"{ticker}: データが取得できませんでした")
                failed_tickers.append(ticker)
                continue
            
            logger.info(f"{ticker}: {len(data)} レコード取得")
            
            # データの保存
            ticker_safe = ticker.replace('.', '_')  # ファイル名用に変換
            data_type = args.interval
            
            if args.format in ['csv', 'both']:
                filepath = fetcher.save_to_csv(data, ticker_safe, data_type)
                logger.info(f"{ticker}: CSV保存完了 - {filepath}")
            
            if args.format in ['parquet', 'both']:
                filepath = fetcher.save_to_parquet(data, ticker_safe, data_type)
                logger.info(f"{ticker}: Parquet保存完了 - {filepath}")
            
            # データサマリーの表示
            logger.info(f"\n{ticker} データサマリー:")
            logger.info(f"  期間: {data.index[0]} から {data.index[-1]}")
            logger.info(f"  レコード数: {len(data)}")
            logger.info(f"  最高値: {data['High'].max():.2f}")
            logger.info(f"  最安値: {data['Low'].min():.2f}")
            logger.info(f"  平均終値: {data['Close'].mean():.2f}")
            logger.info(f"  合計出来高: {data['Volume'].sum():,.0f}")
            
            # ファンダメンタルデータの取得
            if args.fundamentals:
                logger.info(f"\n{ticker}: ファンダメンタルデータ取得中...")
                
                # 企業情報
                company_info = fetcher.fetch_company_info(ticker)
                if company_info:
                    info_path = f"{args.output_dir}/{ticker_safe}_company_info.json"
                    save_json_data(company_info, info_path)
                    logger.info(f"  企業情報保存: {info_path}")
                    
                    # 主要指標の表示
                    logger.info(f"  企業名: {company_info.get('company_name', 'N/A')}")
                    logger.info(f"  セクター: {company_info.get('sector', 'N/A')}")
                    logger.info(f"  時価総額: ${company_info.get('market_cap', 0):,.0f}")
                    logger.info(f"  PER: {company_info.get('pe_ratio', 0):.2f}")
                    logger.info(f"  配当利回り: {company_info.get('dividend_yield', 0)*100:.2f}%")
                
                # ファンダメンタル指標
                fundamentals = fetcher.calculate_fundamental_metrics(ticker)
                if fundamentals:
                    fund_path = f"{args.output_dir}/{ticker_safe}_fundamentals.json"
                    save_json_data(fundamentals, fund_path)
                    logger.info(f"  ファンダメンタル指標保存: {fund_path}")
                    
                    # 主要指標の表示
                    for key, value in fundamentals.items():
                        if value and not isinstance(value, str):
                            logger.info(f"  {key}: {value:.2f}")
                
                # 財務諸表
                statements = fetcher.fetch_financial_statements(ticker)
                if statements:
                    for stmt_name, stmt_data in statements.items():
                        if not stmt_data.empty:
                            stmt_path = f"{args.output_dir}/{ticker_safe}_{stmt_name}.csv"
                            stmt_data.to_csv(stmt_path)
                            logger.info(f"  {stmt_name}保存: {stmt_path}")
            
            # オプションデータの取得
            if args.options:
                logger.info(f"\n{ticker}: オプションデータ取得中...")
                
                options_data = fetcher.fetch_options_data(ticker)
                if options_data:
                    for exp_date, option_chain in options_data.items():
                        # Calls
                        if not option_chain['calls'].empty:
                            calls_path = f"{args.output_dir}/{ticker_safe}_calls_{exp_date}.csv"
                            option_chain['calls'].to_csv(calls_path, index=False)
                            logger.info(f"  Calls保存 ({exp_date}): {calls_path}")
                        
                        # Puts
                        if not option_chain['puts'].empty:
                            puts_path = f"{args.output_dir}/{ticker_safe}_puts_{exp_date}.csv"
                            option_chain['puts'].to_csv(puts_path, index=False)
                            logger.info(f"  Puts保存 ({exp_date}): {puts_path}")
                else:
                    logger.warning(f"{ticker}: オプションデータなし")
            
            successful_tickers.append(ticker)
            
        except Exception as e:
            logger.error(f"{ticker}: エラーが発生しました - {e}")
            failed_tickers.append(ticker)
            continue
    
    # 結果サマリー
    logger.info(f"\n{'='*50}")
    logger.info("処理完了サマリー")
    logger.info(f"{'='*50}")
    logger.info(f"成功: {len(successful_tickers)} 銘柄")
    if successful_tickers:
        logger.info(f"  {', '.join(successful_tickers)}")
    
    if failed_tickers:
        logger.warning(f"失敗: {len(failed_tickers)} 銘柄")
        logger.warning(f"  {', '.join(failed_tickers)}")
    
    logger.info(f"\nデータ保存先: {args.output_dir}")
    
    # 終了コード
    if failed_tickers and not successful_tickers:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()