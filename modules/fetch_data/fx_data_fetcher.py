"""
FXデータ取得モジュール
複数のAPIから為替データを取得し、ローカルまたはS3に保存
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Tuple
import yfinance as yf
from forex_python.converter import CurrencyRates, CurrencyCodes
import requests
import time
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FXDataFetcher:
    """FXデータ取得クラス"""
    
    def __init__(self, data_dir: str = "/Users/oharayousuke/trade/data/fx"):
        """
        初期化
        
        Args:
            data_dir: データ保存ディレクトリ
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # 主要通貨ペア
        self.major_pairs = [
            'EURUSD', 'USDJPY', 'GBPUSD', 'USDCHF',
            'AUDUSD', 'USDCAD', 'NZDUSD', 'EURJPY',
            'GBPJPY', 'EURGBP', 'AUDJPY', 'EURAUD'
        ]
        
        # Yahoo Finance用のティッカーシンボル
        self.yf_symbols = {
            'EURUSD': 'EURUSD=X',
            'USDJPY': 'JPY=X',
            'GBPUSD': 'GBPUSD=X',
            'USDCHF': 'CHF=X',
            'AUDUSD': 'AUDUSD=X',
            'USDCAD': 'CAD=X',
            'NZDUSD': 'NZDUSD=X',
            'EURJPY': 'EURJPY=X',
            'GBPJPY': 'GBPJPY=X',
            'EURGBP': 'EURGBP=X',
            'AUDJPY': 'AUDJPY=X',
            'EURAUD': 'EURAUD=X'
        }
        
    def fetch_yahoo_finance_data(
        self,
        pair: str,
        start_date: str,
        end_date: Optional[str] = None,
        interval: str = '1d'
    ) -> pd.DataFrame:
        """
        Yahoo Financeから為替データを取得
        
        Args:
            pair: 通貨ペア (例: 'EURUSD')
            start_date: 開始日 (YYYY-MM-DD)
            end_date: 終了日 (YYYY-MM-DD)
            interval: データ間隔 ('1m','2m','5m','15m','30m','60m','90m','1h','1d','5d','1wk','1mo','3mo')
        
        Returns:
            pd.DataFrame: OHLCV データ
        """
        try:
            symbol = self.yf_symbols.get(pair, f"{pair}=X")
            ticker = yf.Ticker(symbol)
            
            if end_date is None:
                end_date = datetime.now().strftime('%Y-%m-%d')
            
            data = ticker.history(
                start=start_date,
                end=end_date,
                interval=interval
            )
            
            if not data.empty:
                data['Pair'] = pair
                logger.info(f"取得成功: {pair} - {len(data)} レコード")
                return data
            else:
                logger.warning(f"データなし: {pair}")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Yahoo Finance取得エラー ({pair}): {e}")
            return pd.DataFrame()
    
    def fetch_alpha_vantage_data(
        self,
        pair: str,
        api_key: str,
        outputsize: str = 'full'
    ) -> pd.DataFrame:
        """
        Alpha Vantageから為替データを取得
        
        Args:
            pair: 通貨ペア (例: 'EUR/USD')
            api_key: Alpha Vantage APIキー
            outputsize: 'compact' (直近100データ) or 'full' (全データ)
        
        Returns:
            pd.DataFrame: 日次為替データ
        """
        try:
            from_currency = pair[:3]
            to_currency = pair[3:6]
            
            url = 'https://www.alphavantage.co/query'
            params = {
                'function': 'FX_DAILY',
                'from_symbol': from_currency,
                'to_symbol': to_currency,
                'apikey': api_key,
                'outputsize': outputsize
            }
            
            response = requests.get(url, params=params)
            data = response.json()
            
            if 'Time Series FX (Daily)' in data:
                df = pd.DataFrame.from_dict(
                    data['Time Series FX (Daily)'],
                    orient='index'
                )
                df.index = pd.to_datetime(df.index)
                df = df.astype(float)
                df.columns = ['Open', 'High', 'Low', 'Close']
                df['Pair'] = pair
                df = df.sort_index()
                
                logger.info(f"Alpha Vantage取得成功: {pair} - {len(df)} レコード")
                return df
            else:
                logger.warning(f"Alpha Vantageデータなし: {pair}")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Alpha Vantage取得エラー ({pair}): {e}")
            return pd.DataFrame()
    
    def fetch_ecb_data(self, base_currency: str = 'EUR') -> pd.DataFrame:
        """
        欧州中央銀行(ECB)から為替レートを取得
        
        Args:
            base_currency: 基準通貨
        
        Returns:
            pd.DataFrame: 為替レート
        """
        try:
            url = 'https://api.exchangerate-api.com/v4/latest/' + base_currency
            response = requests.get(url)
            data = response.json()
            
            df = pd.DataFrame([data['rates']])
            df['date'] = pd.to_datetime(data['date'])
            df['base'] = base_currency
            
            logger.info(f"ECBデータ取得成功: {base_currency}")
            return df
            
        except Exception as e:
            logger.error(f"ECBデータ取得エラー: {e}")
            return pd.DataFrame()
    
    def fetch_realtime_rates(self) -> Dict[str, float]:
        """
        リアルタイム為替レートを取得
        
        Returns:
            Dict: 通貨ペアと現在レート
        """
        try:
            cr = CurrencyRates()
            rates = {}
            
            for pair in self.major_pairs:
                from_curr = pair[:3]
                to_curr = pair[3:6]
                try:
                    rate = cr.get_rate(from_curr, to_curr)
                    rates[pair] = rate
                    time.sleep(0.1)  # API制限対策
                except:
                    continue
            
            logger.info(f"リアルタイムレート取得: {len(rates)} ペア")
            return rates
            
        except Exception as e:
            logger.error(f"リアルタイムレート取得エラー: {e}")
            return {}
    
    def fetch_historical_data(
        self,
        pairs: Optional[List[str]] = None,
        start_date: str = '2020-01-01',
        end_date: Optional[str] = None,
        interval: str = '1d'
    ) -> Dict[str, pd.DataFrame]:
        """
        複数通貨ペアの履歴データを一括取得
        
        Args:
            pairs: 通貨ペアリスト
            start_date: 開始日
            end_date: 終了日
            interval: データ間隔
        
        Returns:
            Dict: 通貨ペアごとのDataFrame
        """
        if pairs is None:
            pairs = self.major_pairs
        
        all_data = {}
        
        for pair in pairs:
            logger.info(f"取得中: {pair}")
            data = self.fetch_yahoo_finance_data(pair, start_date, end_date, interval)
            
            if not data.empty:
                all_data[pair] = data
                time.sleep(0.5)  # API制限対策
        
        return all_data
    
    def save_to_csv(
        self,
        data: pd.DataFrame,
        pair: str,
        data_type: str = 'daily'
    ) -> str:
        """
        データをCSVファイルに保存
        
        Args:
            data: 保存するデータ
            pair: 通貨ペア
            data_type: データタイプ
        
        Returns:
            str: 保存先パス
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{pair}_{data_type}_{timestamp}.csv"
        filepath = self.data_dir / filename
        
        data.to_csv(filepath, index=True)
        logger.info(f"CSV保存: {filepath}")
        return str(filepath)
    
    def save_to_parquet(
        self,
        data: pd.DataFrame,
        pair: str,
        data_type: str = 'daily'
    ) -> str:
        """
        データをParquetファイルに保存（圧縮効率が良い）
        
        Args:
            data: 保存するデータ
            pair: 通貨ペア
            data_type: データタイプ
        
        Returns:
            str: 保存先パス
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{pair}_{data_type}_{timestamp}.parquet"
        filepath = self.data_dir / filename
        
        data.to_parquet(filepath, index=True)
        logger.info(f"Parquet保存: {filepath}")
        return str(filepath)
    
    def load_latest_data(self, pair: str, file_format: str = 'csv') -> pd.DataFrame:
        """
        最新の保存データを読み込み
        
        Args:
            pair: 通貨ペア
            file_format: ファイル形式 ('csv' or 'parquet')
        
        Returns:
            pd.DataFrame: 読み込んだデータ
        """
        pattern = f"{pair}_*.{file_format}"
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
    
    def calculate_technical_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        テクニカル指標を計算
        
        Args:
            data: OHLCVデータ
        
        Returns:
            pd.DataFrame: テクニカル指標を追加したデータ
        """
        df = data.copy()
        
        # 移動平均
        df['SMA_20'] = df['Close'].rolling(window=20).mean()
        df['SMA_50'] = df['Close'].rolling(window=50).mean()
        df['EMA_12'] = df['Close'].ewm(span=12).mean()
        df['EMA_26'] = df['Close'].ewm(span=26).mean()
        
        # MACD
        df['MACD'] = df['EMA_12'] - df['EMA_26']
        df['MACD_signal'] = df['MACD'].ewm(span=9).mean()
        df['MACD_hist'] = df['MACD'] - df['MACD_signal']
        
        # RSI
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        # ボリンジャーバンド
        df['BB_middle'] = df['Close'].rolling(window=20).mean()
        bb_std = df['Close'].rolling(window=20).std()
        df['BB_upper'] = df['BB_middle'] + (bb_std * 2)
        df['BB_lower'] = df['BB_middle'] - (bb_std * 2)
        
        # ATR (Average True Range)
        high_low = df['High'] - df['Low']
        high_close = np.abs(df['High'] - df['Close'].shift())
        low_close = np.abs(df['Low'] - df['Close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        df['ATR'] = true_range.rolling(window=14).mean()
        
        # ボラティリティ
        df['Volatility'] = df['Close'].pct_change().rolling(window=20).std() * np.sqrt(252)
        
        # リターン
        df['Returns'] = df['Close'].pct_change()
        df['Log_Returns'] = np.log(df['Close'] / df['Close'].shift(1))
        
        return df


def main():
    """メイン実行関数"""
    fetcher = FXDataFetcher()
    
    # 主要通貨ペアの日次データを取得
    print("主要通貨ペアの履歴データを取得中...")
    historical_data = fetcher.fetch_historical_data(
        pairs=['EURUSD', 'USDJPY', 'GBPUSD'],
        start_date='2023-01-01',
        interval='1d'
    )
    
    # テクニカル指標を計算して保存
    for pair, data in historical_data.items():
        if not data.empty:
            # テクニカル指標を追加
            data_with_indicators = fetcher.calculate_technical_indicators(data)
            
            # CSV形式で保存
            fetcher.save_to_csv(data_with_indicators, pair, 'daily_with_indicators')
            
            # Parquet形式でも保存（圧縮効率が良い）
            fetcher.save_to_parquet(data_with_indicators, pair, 'daily_with_indicators')
            
            print(f"{pair}: {len(data)} レコード保存完了")
    
    # リアルタイムレートを取得
    print("\nリアルタイムレート取得中...")
    realtime_rates = fetcher.fetch_realtime_rates()
    for pair, rate in realtime_rates.items():
        print(f"{pair}: {rate:.4f}")


if __name__ == "__main__":
    main()