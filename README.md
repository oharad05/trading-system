# 統計的取引システム開発プロジェクト

## 概要
データサイエンスと機械学習の技術を活用した、FX・株式市場向けの自動取引システムの開発プロジェクトです。統計的手法と最新の機械学習アルゴリズムを組み合わせ、リスク管理を重視した安定収益を目指します。

## 主要戦略

### 1. 統計的アービトラージシステム

#### 1.1 ペアトレーディング戦略
相関の高い銘柄ペアの価格乖離を利用した市場中立型戦略です。

**主要技術：**
- 共和分検定（Engle-Granger test, Johansen test）
- Ornstein-Uhlenbeck過程によるmean-reversion分析
- カルマンフィルターによる動的ヘッジ比率の推定

**参考文献：**
- [Pairs Trading: Quantitative Methods and Analysis](https://www.wiley.com/en-us/Pairs+Trading%3A+Quantitative+Methods+and+Analysis-p-9780471460671)
- [Statistical Arbitrage in the U.S. Equities Market](https://www.math.nyu.edu/faculty/avellane/AvellanedaLeeStatArb20090616.pdf)
- [A New Approach to Modeling and Estimation for Pairs Trading](http://jonathankinlay.com/2016/09/new-approach-modeling-estimation-pairs-trading/)

#### 1.2 実装例
```python
# 共和分検定によるペア選定
from statsmodels.tsa.stattools import coint
import numpy as np

def find_cointegrated_pairs(data, p_value_threshold=0.05):
    n = data.shape[1]
    pairs = []
    for i in range(n):
        for j in range(i+1, n):
            score, pvalue, _ = coint(data[:, i], data[:, j])
            if pvalue < p_value_threshold:
                pairs.append((i, j, pvalue))
    return pairs
```

### 2. 機械学習ベースの価格予測モデル

#### 2.1 特徴量エンジニアリング
**テクニカル指標：**
- 移動平均（SMA, EMA, WMA）
- オシレーター系（RSI, MACD, Stochastic）
- ボラティリティ指標（ATR, Bollinger Bands）
- 出来高分析（OBV, Volume Profile）

**市場マイクロストラクチャー特徴量：**
- オーダーブックの不均衡
- Bid-Askスプレッド
- 取引フロー分析

**参考文献：**
- [Advances in Financial Machine Learning](https://www.wiley.com/en-us/Advances+in+Financial+Machine+Learning-p-9781119482086)
- [Machine Learning for Asset Managers](https://www.cambridge.org/core/books/machine-learning-for-asset-managers/6D9211305EA2E425D33A9F38D0AE3545)
- [Feature Engineering for Machine Learning in Finance](https://arxiv.org/abs/2012.07109)

#### 2.2 予測モデル

**時系列モデル：**
- LSTM/GRU ニューラルネットワーク
- Transformer ベースモデル（Temporal Fusion Transformers）
- Prophet（Facebook）

**アンサンブル学習：**
- LightGBM/XGBoost/CatBoost
- Random Forest
- Stacking/Blending

**参考文献：**
- [Deep Learning for Time Series Forecasting](https://machinelearningmastery.com/deep-learning-for-time-series-forecasting/)
- [Temporal Fusion Transformers for Interpretable Multi-horizon Time Series Forecasting](https://arxiv.org/abs/1912.09363)
- [N-BEATS: Neural basis expansion analysis for interpretable time series forecasting](https://arxiv.org/abs/1905.10437)

### 3. マーケットマイクロストラクチャー分析

#### 3.1 高頻度取引データ分析
- Tick データの処理と分析
- Volume Weighted Average Price (VWAP) 戦略
- Time Weighted Average Price (TWAP) 戦略
- 流動性予測モデル

**参考文献：**
- [Market Microstructure Theory](https://www.wiley.com/en-us/Market+Microstructure+Theory-p-9781557864437)
- [High-Frequency Trading: A Practical Guide to Algorithmic Strategies and Trading Systems](https://www.wiley.com/en-us/High+Frequency+Trading%3A+A+Practical+Guide+to+Algorithmic+Strategies+and+Trading+Systems%2C+2nd+Edition-p-9781118343500)
- [Empirical Market Microstructure](https://academic.oup.com/book/7962)

### 4. リスク管理フレームワーク

#### 4.1 リスク計測手法
- Value at Risk (VaR)
- Conditional Value at Risk (CVaR)
- Maximum Drawdown
- Sharpe Ratio / Sortino Ratio

#### 4.2 ポジションサイジング
- Kelly基準
- リスクパリティ
- 最大ドローダウン制約付き最適化

**参考文献：**
- [Risk Management and Financial Institutions](https://www.wiley.com/en-us/Risk+Management+and+Financial+Institutions%2C+5th+Edition-p-9781119448112)
- [The Kelly Capital Growth Investment Criterion](https://www.worldscientific.com/worldscibooks/10.1142/7598)
- [Portfolio Risk Analysis](https://press.princeton.edu/books/hardcover/9780691128283/portfolio-risk-analysis)

### 5. センチメント分析

#### 5.1 データソース
- ニュース記事（Reuters, Bloomberg）
- ソーシャルメディア（Twitter/X, Reddit）
- 経済指標発表
- アナリストレポート

#### 5.2 自然言語処理技術
- BERT/FinBERT による金融テキスト分析
- GPT ベースの市場センチメント抽出
- トピックモデリング（LDA, BERTopic）

**参考文献：**
- [FinBERT: Financial Sentiment Analysis with Pre-trained Language Models](https://arxiv.org/abs/1908.10063)
- [Natural Language Processing in Finance](https://www.cambridge.org/core/journals/journal-of-financial-data-science/article/natural-language-processing-in-finance/7B7A2CB48B0B5A6F93090C31F1C3A9C8)

## 技術スタック

### データ取得・処理
```python
# 株価データ
yfinance          # Yahoo Finance API
alpha_vantage     # Alpha Vantage API
quandl           # Quandl Financial Data

# FX/暗号通貨
ccxt             # 暗号通貨取引所API統合
forex-python     # 外国為替レート

# データ処理
pandas           # データフレーム操作
numpy            # 数値計算
ta-lib           # テクニカル分析
```

### バックテスト環境
```python
backtrader       # バックテストフレームワーク
zipline          # Quantopian開発のバックテスター
vectorbt         # ベクトル化バックテスト
pyfolio          # ポートフォリオ分析
```

**参考文献：**
- [Backtrader Documentation](https://www.backtrader.com/docu/)
- [Zipline Algorithm Trading Library](https://zipline.io/)
- [vectorbt Documentation](https://vectorbt.dev/)

### 機械学習
```python
# 基本的な機械学習
scikit-learn     # 機械学習ライブラリ
lightgbm         # 勾配ブースティング
xgboost          # 勾配ブースティング

# 深層学習
tensorflow       # ディープラーニング
pytorch          # ディープラーニング
keras            # 高レベルニューラルネットワークAPI

# 時系列予測
prophet          # Facebook時系列予測
statsmodels      # 統計モデリング
arch             # ARCH/GARCHモデル
```

### リアルタイム処理
```python
# メッセージング
apache-kafka     # 分散ストリーミング
redis            # インメモリデータストア
rabbitmq         # メッセージブローカー

# データベース
postgresql       # リレーショナルDB
influxdb         # 時系列データベース
mongodb          # NoSQLデータベース
```

### 可視化・UI
```python
dash             # Webアプリケーション
streamlit        # データアプリ構築
plotly           # インタラクティブ可視化
matplotlib       # 静的グラフ
seaborn          # 統計的可視化
```

## システムアーキテクチャ

```
┌─────────────────────────────────────────────────────────────┐
│                        データ取得層                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │市場データ│  │ニュース  │  │SNS       │  │経済指標  │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                      データ処理・保存層                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │前処理        │  │特徴量生成    │  │データベース  │    │
│  │クレンジング  │  │エンジニアリング│  │(時系列DB)    │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                        分析・予測層                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │統計分析  │  │機械学習  │  │深層学習  │  │センチメント│  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                      戦略・実行層                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │シグナル生成  │  │リスク管理    │  │注文執行      │    │
│  │ポジション管理│  │ポートフォリオ│  │スリッページ  │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                    モニタリング・評価層                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │パフォーマンス│  │リアルタイム  │  │アラート      │    │
│  │分析          │  │ダッシュボード│  │通知          │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## データ取得コマンド実行例

### 環境セットアップ

```bash
# 必要なパッケージのインストール
pip install -r requirements.txt

# 実行権限の付与
chmod +x fetch_fx_data.py
chmod +x fetch_stock_data.py
```

### FXデータ取得

```bash
# 1. 全ての主要通貨ペアの2024年データを取得
python3 fetch_fx_data.py --all --start 2024-01-01

# 2. 特定の通貨ペアを指定期間で取得
python3 fetch_fx_data.py --pairs EURUSD USDJPY GBPUSD --start 2024-01-01 --end 2024-03-31

# 3. 1時間足データを取得（デイトレード用）
python3 fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --interval 1h

# 4. テクニカル指標付きで取得（分析用）
python3 fetch_fx_data.py --pairs EURUSD USDJPY --start 2024-01-01 --indicators

# 5. リアルタイムレート付きで取得
python3 fetch_fx_data.py --all --start 2024-01-01 --realtime

# 6. CSV形式で保存（Excel等で開く場合、pyarrow不要）
python3 fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --format csv

# 7. 詳細ログ付きで実行（デバッグ用）
python3 fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --verbose
```

### 株式データ取得

```bash
# 1. 米国主要株の2024年データを取得
python3 fetch_stock_data.py --us-stocks --start 2024-01-01

# 2. 日本株主要銘柄を取得
python3 fetch_stock_data.py --jp-stocks --start 2024-01-01

# 3. 特定銘柄のファンダメンタルデータ付きで取得
python3 fetch_stock_data.py --tickers AAPL MSFT GOOGL --start 2024-01-01 --fundamentals

# 4. 主要インデックスを取得（S&P500、日経平均等）
python3 fetch_stock_data.py --indices --start 2024-01-01

# 5. セクター別パフォーマンスを取得（マーケット分析用）
python3 fetch_stock_data.py --sector-performance

# 6. オプションデータ付きで取得（オプション戦略用）
python3 fetch_stock_data.py --tickers AAPL --start 2024-01-01 --options

# 7. 5分足データを取得（高頻度取引用）
python3 fetch_stock_data.py --tickers AAPL TSLA --start 2024-01-01 --interval 5m

# 8. CSV形式で保存（pyarrow不要）
python3 fetch_stock_data.py --tickers AAPL --start 2024-01-01 --format csv
```

### データ統合

```bash
# 1. FXデータの統合（複数の日付ファイルを1つに）
python3 consolidate_data.py --type fx --remove-duplicates

# 2. 株式データの統合
python3 consolidate_data.py --type stocks --remove-duplicates

# 3. 全データを統合（FX + 株式）
python3 consolidate_data.py --type all --remove-duplicates --output-format csv

# 4. 元ファイルを保持したまま統合
python3 consolidate_data.py --type all --keep-original

# 5. ドライラン（実際には統合せず、対象ファイルを確認）
python3 consolidate_data.py --type all --dry-run

# 6. 最小ファイル数を指定（1ファイルのみでも統合）
python3 consolidate_data.py --type all --min-files 1

# 7. 詳細ログ付きで実行
python3 consolidate_data.py --type all --remove-duplicates --verbose
```

### データ格納場所

#### デフォルトのデータ格納パス

```
/Users/oharayousuke/trade/data/
├── fx/                           # FXデータ格納場所
│   ├── EURUSD_1d_20240101_143022.csv
│   ├── EURUSD_1d_20240102_143045.csv
│   ├── EURUSD_consolidated_20240101_20241231.csv  # 統合済み
│   ├── USDJPY_1d_20240101_143103.csv
│   └── ...（その他の通貨ペア）
├── stocks/                       # 株式データ格納場所
│   ├── AAPL_1d_20240101_150122.csv
│   ├── AAPL_1d_20240102_150145.csv
│   ├── AAPL_consolidated_20240101_20241231.csv    # 統合済み
│   ├── AAPL_company_info.json
│   ├── AAPL_fundamentals.json
│   ├── 7203_T_1d_20240101_151234.csv  # 日本株（トヨタ）
│   └── sector_performance_20240101_152345.csv
├── .backup/                      # 統合前の元ファイルバックアップ
├── raw/                          # 生データ
└── processed/                    # 処理済みデータ
```

#### ファイル命名規則

- **FXデータ**: `{通貨ペア}_{間隔}_{日付}_{時刻}.{拡張子}`
  - 例: `EURUSD_1d_20240101_143022.parquet`
  - 例: `USDJPY_1h_with_indicators_20240101_143022.csv`

- **株式データ**: `{ティッカー}_{間隔}_{日付}_{時刻}.{拡張子}`
  - 例: `AAPL_1d_20240101_150122.parquet`
  - 例: `7203_T_1d_20240101_151234.csv`（日本株）

- **ファンダメンタルデータ**: `{ティッカー}_{データ種別}.{拡張子}`
  - 例: `AAPL_company_info.json`
  - 例: `AAPL_income_statement.csv`

#### カスタム出力ディレクトリの指定

```bash
# FXデータを別の場所に保存
python fetch_fx_data.py --all --start 2024-01-01 --output-dir ~/Documents/fx_data

# 株式データを別の場所に保存
python fetch_stock_data.py --us-stocks --start 2024-01-01 --output-dir ~/Documents/stock_data
```

### よく使うコマンドの組み合わせ

```bash
# 毎日実行：最新データの取得（cronで自動化可能）
python fetch_fx_data.py --all --start $(date -v-7d +%Y-%m-%d) --indicators
python fetch_stock_data.py --us-stocks --start $(date -v-7d +%Y-%m-%d)

# 週次分析用：1週間分の詳細データ
python fetch_fx_data.py --all --start $(date -v-7d +%Y-%m-%d) --interval 1h --indicators
python fetch_stock_data.py --us-stocks --start $(date -v-7d +%Y-%m-%d) --fundamentals

# バックテスト用：長期間の日次データ
python fetch_fx_data.py --all --start 2020-01-01 --end 2023-12-31
python fetch_stock_data.py --us-stocks --start 2020-01-01 --end 2023-12-31
```

### トラブルシューティング

```bash
# エラー時の対処法

# 1. 認証エラーの場合
pip install --upgrade yfinance

# 2. データ取得制限の場合（レート制限）
# --verboseオプションで詳細を確認
python fetch_fx_data.py --pairs EURUSD --start 2024-01-01 --verbose

# 3. ディレクトリ作成エラーの場合
mkdir -p /Users/oharayousuke/trade/data/fx
mkdir -p /Users/oharayousuke/trade/data/stocks
```

## 開発ロードマップ

### Phase 1: 基礎構築（1-2ヶ月）
- [x] 開発環境のセットアップ
- [x] データ取得パイプラインの構築
- [ ] 基本的なバックテストフレームワークの実装
- [ ] データベース設計と実装

### Phase 2: 戦略開発（2-3ヶ月）
- [ ] 統計的アービトラージ戦略の実装
- [ ] 機械学習モデルの開発
- [ ] リスク管理システムの構築
- [ ] バックテストによる戦略検証

### Phase 3: システム統合（1-2ヶ月）
- [ ] リアルタイムデータ処理システム
- [ ] 自動取引実行システム
- [ ] モニタリングダッシュボード
- [ ] アラート・通知システム

### Phase 4: 最適化と本番運用（継続的）
- [ ] パフォーマンスチューニング
- [ ] 戦略の継続的改善
- [ ] リスク管理の高度化
- [ ] スケーラビリティの向上

## パフォーマンス評価指標

### リターン指標
- 年率リターン（Annualized Return）
- 累積リターン（Cumulative Return）
- 月次リターン分布

### リスク指標
- ボラティリティ（標準偏差）
- 最大ドローダウン（Maximum Drawdown）
- VaR（Value at Risk）
- CVaR（Conditional Value at Risk）

### リスク調整後リターン
- Sharpe Ratio
- Sortino Ratio
- Calmar Ratio
- Information Ratio

### 取引効率
- 勝率（Win Rate）
- 損益比（Profit Factor）
- 平均保有期間
- 取引頻度

## 重要な注意事項

### リスク管理
1. **資金管理**: 投資資金の適切な配分（Kelly基準等）
2. **ストップロス**: 各ポジションに対する損失制限
3. **分散投資**: 複数の戦略・資産への分散
4. **レバレッジ管理**: 適切なレバレッジレベルの維持

### 法規制・コンプライアンス
- 金融商品取引法の遵守
- 税務申告の適切な実施
- 取引所規約の遵守
- 個人情報保護

### システムセキュリティ
- APIキーの安全な管理
- 暗号化通信の使用
- 定期的なセキュリティ監査
- バックアップとリカバリー計画

## 参考書籍・論文

### 必読書
1. **[Quantitative Trading: How to Build Your Own Algorithmic Trading Business](https://www.wiley.com/en-us/Quantitative+Trading%3A+How+to+Build+Your+Own+Algorithmic+Trading+Business-p-9780470284889)** - Ernest P. Chan
2. **[Algorithmic Trading: Winning Strategies and Their Rationale](https://www.wiley.com/en-us/Algorithmic+Trading%3A+Winning+Strategies+and+Their+Rationale-p-9781118460146)** - Ernest P. Chan
3. **[Python for Finance](https://www.oreilly.com/library/view/python-for-finance/9781492024323/)** - Yves Hilpisch
4. **[Machine Learning for Algorithmic Trading](https://www.packtpub.com/product/machine-learning-for-algorithmic-trading-second-edition/9781839217715)** - Stefan Jansen

### 重要論文
1. **[The Econometrics of Financial Markets](https://press.princeton.edu/books/hardcover/9780691043012/the-econometrics-of-financial-markets)** - Campbell, Lo, MacKinlay
2. **[Optimal Execution of Portfolio Transactions](https://www.math.nyu.edu/faculty/chriss/optliq_f.pdf)** - Almgren & Chriss
3. **[Statistical Arbitrage in the U.S. Equities Market](https://www.math.nyu.edu/faculty/avellane/AvellanedaLeeStatArb20090616.pdf)** - Avellaneda & Lee

### オンラインリソース
- [QuantStart](https://www.quantstart.com/) - クオンツトレーディング学習リソース
- [Quantopian Lectures](https://gist.github.com/ih2502mk/50d6a6e0dd3818b7e5c3) - クオンツファイナンス講座アーカイブ
- [Papers With Code - Finance](https://paperswithcode.com/task/stock-market-prediction) - 金融機械学習論文とコード
- [arXiv Quantitative Finance](https://arxiv.org/list/q-fin/recent) - 最新のクオンツ研究論文

## ライセンス
このプロジェクトは個人使用を目的としています。商用利用の際は別途ライセンスが必要です。

## 免責事項
このシステムは教育・研究目的で開発されています。実際の取引に使用する際は自己責任で行ってください。過去のパフォーマンスは将来の結果を保証するものではありません。

---
最終更新日: 2024年