"""
株式データ取得モジュール
日本株・米国株のデータを複数のAPIから取得し、ローカルまたはS3に保存
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Tuple
import yfinance as yf
import requests
import time
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StockDataFetcher:
    """株式データ取得クラス"""
    
    def __init__(self, data_dir: str = "/Users/oharayousuke/trade/data/stocks"):
        """
        初期化
        
        Args:
            data_dir: データ保存ディレクトリ
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # 日本株の主要銘柄
        self.jp_stocks = {
            'トヨタ': '7203.T',
            'ソニー': '6758.T',
            '任天堂': '7974.T',
            'ソフトバンク': '9984.T',
            'ファーストリテイリング': '9983.T',
            '東京エレクトロン': '8035.T',
            'キーエンス': '6861.T',
            '三菱UFJ': '8306.T',
            'NTT': '9432.T',
            'KDDI': '9433.T'
        }
        
        # 米国株の主要銘柄
        self.us_stocks = {
            'Apple': 'AAPL',
            'Microsoft': 'MSFT',
            'Amazon': 'AMZN',
            'Google': 'GOOGL',
            'Meta': 'META',
            'Tesla': 'TSLA',
            'NVIDIA': 'NVDA',
            'Berkshire': 'BRK-B',
            'JPMorgan': 'JPM',
            'Johnson&Johnson': 'JNJ'
        }
        
        # インデックス
        self.indices = {
            'SP500': '^GSPC',
            'NASDAQ': '^IXIC',
            'DOW': '^DJI',
            'NIKKEI': '^N225',
            'TOPIX': '^TOPX',
            'VIX': '^VIX'
        }
        
    def fetch_stock_data(
        self,
        ticker: str,
        start_date: str,
        end_date: Optional[str] = None,
        interval: str = '1d'
    ) -> pd.DataFrame:
        """
        Yahoo Financeから株価データを取得
        
        Args:
            ticker: ティッカーシンボル
            start_date: 開始日 (YYYY-MM-DD)
            end_date: 終了日 (YYYY-MM-DD)
            interval: データ間隔
        
        Returns:
            pd.DataFrame: OHLCV データ
        """
        try:
            stock = yf.Ticker(ticker)
            
            if end_date is None:
                end_date = datetime.now().strftime('%Y-%m-%d')
            
            data = stock.history(
                start=start_date,
                end=end_date,
                interval=interval
            )
            
            if not data.empty:
                data['Ticker'] = ticker
                logger.info(f"取得成功: {ticker} - {len(data)} レコード")
                return data
            else:
                logger.warning(f"データなし: {ticker}")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"株価データ取得エラー ({ticker}): {e}")
            return pd.DataFrame()
    
    def fetch_company_info(self, ticker: str) -> Dict:
        """
        企業情報を取得
        
        Args:
            ticker: ティッカーシンボル
        
        Returns:
            Dict: 企業情報
        """
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            
            # 主要な情報を抽出
            company_info = {
                'ticker': ticker,
                'company_name': info.get('longName', ''),
                'sector': info.get('sector', ''),
                'industry': info.get('industry', ''),
                'market_cap': info.get('marketCap', 0),
                'pe_ratio': info.get('trailingPE', 0),
                'dividend_yield': info.get('dividendYield', 0),
                'beta': info.get('beta', 0),
                '52_week_high': info.get('fiftyTwoWeekHigh', 0),
                '52_week_low': info.get('fiftyTwoWeekLow', 0),
                'avg_volume': info.get('averageVolume', 0),
                'shares_outstanding': info.get('sharesOutstanding', 0)
            }
            
            logger.info(f"企業情報取得成功: {ticker}")
            return company_info
            
        except Exception as e:
            logger.error(f"企業情報取得エラー ({ticker}): {e}")
            return {}
    
    def fetch_financial_statements(self, ticker: str) -> Dict[str, pd.DataFrame]:
        """
        財務諸表を取得
        
        Args:
            ticker: ティッカーシンボル
        
        Returns:
            Dict: 財務諸表のDataFrame辞書
        """
        try:
            stock = yf.Ticker(ticker)
            
            statements = {
                'income_statement': stock.financials,
                'balance_sheet': stock.balance_sheet,
                'cash_flow': stock.cashflow
            }
            
            # 四半期データも取得
            quarterly_statements = {
                'quarterly_income': stock.quarterly_financials,
                'quarterly_balance': stock.quarterly_balance_sheet,
                'quarterly_cashflow': stock.quarterly_cashflow
            }
            
            statements.update(quarterly_statements)
            
            logger.info(f"財務諸表取得成功: {ticker}")
            return statements
            
        except Exception as e:
            logger.error(f"財務諸表取得エラー ({ticker}): {e}")
            return {}
    
    def fetch_options_data(self, ticker: str) -> Dict[str, pd.DataFrame]:
        """
        オプションデータを取得
        
        Args:
            ticker: ティッカーシンボル
        
        Returns:
            Dict: オプションチェーンデータ
        """
        try:
            stock = yf.Ticker(ticker)
            
            # 利用可能な満期日を取得
            expirations = stock.options
            
            if not expirations:
                logger.warning(f"オプションデータなし: {ticker}")
                return {}
            
            options_data = {}
            
            # 直近3つの満期日のデータを取得
            for exp_date in expirations[:3]:
                opt = stock.option_chain(exp_date)
                options_data[exp_date] = {
                    'calls': opt.calls,
                    'puts': opt.puts
                }
            
            logger.info(f"オプションデータ取得成功: {ticker}")
            return options_data
            
        except Exception as e:
            logger.error(f"オプションデータ取得エラー ({ticker}): {e}")
            return {}
    
    def fetch_multiple_stocks(
        self,
        tickers: List[str],
        start_date: str,
        end_date: Optional[str] = None,
        interval: str = '1d'
    ) -> Dict[str, pd.DataFrame]:
        """
        複数銘柄のデータを一括取得
        
        Args:
            tickers: ティッカーシンボルのリスト
            start_date: 開始日
            end_date: 終了日
            interval: データ間隔
        
        Returns:
            Dict: ティッカーごとのDataFrame
        """
        all_data = {}
        
        for ticker in tickers:
            logger.info(f"取得中: {ticker}")
            data = self.fetch_stock_data(ticker, start_date, end_date, interval)
            
            if not data.empty:
                all_data[ticker] = data
                time.sleep(0.5)  # API制限対策
        
        return all_data
    
    def fetch_sector_performance(self) -> pd.DataFrame:
        """
        セクター別パフォーマンスを取得
        
        Returns:
            pd.DataFrame: セクター別パフォーマンス
        """
        sector_etfs = {
            'Technology': 'XLK',
            'Healthcare': 'XLV',
            'Financials': 'XLF',
            'Energy': 'XLE',
            'Consumer Discretionary': 'XLY',
            'Consumer Staples': 'XLP',
            'Industrials': 'XLI',
            'Materials': 'XLB',
            'Real Estate': 'XLRE',
            'Utilities': 'XLU',
            'Communications': 'XLC'
        }
        
        sector_data = []
        
        for sector, etf in sector_etfs.items():
            try:
                ticker = yf.Ticker(etf)
                hist = ticker.history(period='1mo')
                
                if not hist.empty:
                    performance = {
                        'Sector': sector,
                        'ETF': etf,
                        'Current_Price': hist['Close'].iloc[-1],
                        '1D_Return': (hist['Close'].iloc[-1] / hist['Close'].iloc[-2] - 1) * 100,
                        '1W_Return': (hist['Close'].iloc[-1] / hist['Close'].iloc[-5] - 1) * 100,
                        '1M_Return': (hist['Close'].iloc[-1] / hist['Close'].iloc[0] - 1) * 100
                    }
                    sector_data.append(performance)
                    
            except Exception as e:
                logger.error(f"セクターデータ取得エラー ({sector}): {e}")
                continue
        
        df = pd.DataFrame(sector_data)
        logger.info(f"セクターパフォーマンス取得完了: {len(df)} セクター")
        return df
    
    def calculate_fundamental_metrics(self, ticker: str) -> Dict:
        """
        ファンダメンタル指標を計算
        
        Args:
            ticker: ティッカーシンボル
        
        Returns:
            Dict: ファンダメンタル指標
        """
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            
            # 財務データを取得
            financials = stock.financials
            balance_sheet = stock.balance_sheet
            
            if financials.empty or balance_sheet.empty:
                return {}
            
            # 主要指標を計算
            metrics = {
                'ROE': self._calculate_roe(financials, balance_sheet),
                'ROA': self._calculate_roa(financials, balance_sheet),
                'Debt_to_Equity': self._calculate_debt_to_equity(balance_sheet),
                'Current_Ratio': self._calculate_current_ratio(balance_sheet),
                'Gross_Margin': self._calculate_gross_margin(financials),
                'Operating_Margin': self._calculate_operating_margin(financials),
                'Net_Margin': self._calculate_net_margin(financials),
                'Revenue_Growth': self._calculate_revenue_growth(financials),
                'EPS_Growth': self._calculate_eps_growth(financials)
            }
            
            logger.info(f"ファンダメンタル指標計算完了: {ticker}")
            return metrics
            
        except Exception as e:
            logger.error(f"ファンダメンタル指標計算エラー ({ticker}): {e}")
            return {}
    
    def _calculate_roe(self, financials: pd.DataFrame, balance_sheet: pd.DataFrame) -> float:
        """ROE計算"""
        try:
            net_income = financials.loc['Net Income'].iloc[0]
            shareholder_equity = balance_sheet.loc['Total Stockholder Equity'].iloc[0]
            return (net_income / shareholder_equity) * 100
        except:
            return np.nan
    
    def _calculate_roa(self, financials: pd.DataFrame, balance_sheet: pd.DataFrame) -> float:
        """ROA計算"""
        try:
            net_income = financials.loc['Net Income'].iloc[0]
            total_assets = balance_sheet.loc['Total Assets'].iloc[0]
            return (net_income / total_assets) * 100
        except:
            return np.nan
    
    def _calculate_debt_to_equity(self, balance_sheet: pd.DataFrame) -> float:
        """負債資本比率計算"""
        try:
            total_debt = balance_sheet.loc['Total Debt'].iloc[0]
            shareholder_equity = balance_sheet.loc['Total Stockholder Equity'].iloc[0]
            return total_debt / shareholder_equity
        except:
            return np.nan
    
    def _calculate_current_ratio(self, balance_sheet: pd.DataFrame) -> float:
        """流動比率計算"""
        try:
            current_assets = balance_sheet.loc['Total Current Assets'].iloc[0]
            current_liabilities = balance_sheet.loc['Total Current Liabilities'].iloc[0]
            return current_assets / current_liabilities
        except:
            return np.nan
    
    def _calculate_gross_margin(self, financials: pd.DataFrame) -> float:
        """粗利益率計算"""
        try:
            gross_profit = financials.loc['Gross Profit'].iloc[0]
            revenue = financials.loc['Total Revenue'].iloc[0]
            return (gross_profit / revenue) * 100
        except:
            return np.nan
    
    def _calculate_operating_margin(self, financials: pd.DataFrame) -> float:
        """営業利益率計算"""
        try:
            operating_income = financials.loc['Operating Income'].iloc[0]
            revenue = financials.loc['Total Revenue'].iloc[0]
            return (operating_income / revenue) * 100
        except:
            return np.nan
    
    def _calculate_net_margin(self, financials: pd.DataFrame) -> float:
        """純利益率計算"""
        try:
            net_income = financials.loc['Net Income'].iloc[0]
            revenue = financials.loc['Total Revenue'].iloc[0]
            return (net_income / revenue) * 100
        except:
            return np.nan
    
    def _calculate_revenue_growth(self, financials: pd.DataFrame) -> float:
        """売上成長率計算"""
        try:
            if len(financials.columns) < 2:
                return np.nan
            current_revenue = financials.loc['Total Revenue'].iloc[0]
            previous_revenue = financials.loc['Total Revenue'].iloc[1]
            return ((current_revenue / previous_revenue) - 1) * 100
        except:
            return np.nan
    
    def _calculate_eps_growth(self, financials: pd.DataFrame) -> float:
        """EPS成長率計算"""
        try:
            if len(financials.columns) < 2:
                return np.nan
            current_eps = financials.loc['Basic EPS'].iloc[0]
            previous_eps = financials.loc['Basic EPS'].iloc[1]
            return ((current_eps / previous_eps) - 1) * 100
        except:
            return np.nan
    
    def save_to_csv(
        self,
        data: pd.DataFrame,
        ticker: str,
        data_type: str = 'daily'
    ) -> str:
        """
        データをCSVファイルに保存
        
        Args:
            data: 保存するデータ
            ticker: ティッカーシンボル
            data_type: データタイプ
        
        Returns:
            str: 保存先パス
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{ticker}_{data_type}_{timestamp}.csv"
        filepath = self.data_dir / filename
        
        data.to_csv(filepath, index=True)
        logger.info(f"CSV保存: {filepath}")
        return str(filepath)
    
    def save_to_parquet(
        self,
        data: pd.DataFrame,
        ticker: str,
        data_type: str = 'daily'
    ) -> str:
        """
        データをParquetファイルに保存
        
        Args:
            data: 保存するデータ
            ticker: ティッカーシンボル
            data_type: データタイプ
        
        Returns:
            str: 保存先パス
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{ticker}_{data_type}_{timestamp}.parquet"
        filepath = self.data_dir / filename
        
        data.to_parquet(filepath, index=True)
        logger.info(f"Parquet保存: {filepath}")
        return str(filepath)
    
    def load_latest_data(self, ticker: str, file_format: str = 'csv') -> pd.DataFrame:
        """
        最新の保存データを読み込み
        
        Args:
            ticker: ティッカーシンボル
            file_format: ファイル形式
        
        Returns:
            pd.DataFrame: 読み込んだデータ
        """
        pattern = f"{ticker}_*.{file_format}"
        files = list(self.data_dir.glob(pattern))
        
        if not files:
            logger.warning(f"ファイルが見つかりません: {pattern}")
            return pd.DataFrame()
        
        latest_file = max(files, key=lambda f: f.stat().st_mtime)
        
        if file_format == 'csv':
            data = pd.read_csv(latest_file, index_col=0, parse_dates=True)
        else:
            data = pd.read_parquet(latest_file)
        
        logger.info(f"データ読み込み: {latest_file}")
        return data


def main():
    """メイン実行関数"""
    fetcher = StockDataFetcher()
    
    # 米国株の主要銘柄データを取得
    print("米国株データ取得中...")
    us_tickers = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    us_data = fetcher.fetch_multiple_stocks(
        us_tickers,
        start_date='2023-01-01',
        interval='1d'
    )
    
    # データを保存
    for ticker, data in us_data.items():
        if not data.empty:
            fetcher.save_to_csv(data, ticker, 'daily')
            fetcher.save_to_parquet(data, ticker, 'daily')
            print(f"{ticker}: {len(data)} レコード保存完了")
    
    # 日本株データを取得
    print("\n日本株データ取得中...")
    jp_tickers = ['7203.T', '6758.T', '9984.T']  # トヨタ、ソニー、ソフトバンク
    jp_data = fetcher.fetch_multiple_stocks(
        jp_tickers,
        start_date='2023-01-01',
        interval='1d'
    )
    
    for ticker, data in jp_data.items():
        if not data.empty:
            fetcher.save_to_csv(data, ticker.replace('.', '_'), 'daily')
            print(f"{ticker}: {len(data)} レコード保存完了")
    
    # セクターパフォーマンスを取得
    print("\nセクターパフォーマンス取得中...")
    sector_perf = fetcher.fetch_sector_performance()
    if not sector_perf.empty:
        fetcher.save_to_csv(sector_perf, 'sector_performance', 'snapshot')
        print(sector_perf)
    
    # 企業情報とファンダメンタル指標を取得
    print("\nAppleの企業情報取得中...")
    apple_info = fetcher.fetch_company_info('AAPL')
    apple_fundamentals = fetcher.calculate_fundamental_metrics('AAPL')
    
    if apple_info:
        print("企業情報:", apple_info)
    if apple_fundamentals:
        print("ファンダメンタル指標:", apple_fundamentals)


if __name__ == "__main__":
    main()