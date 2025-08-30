#!/bin/bash
# complete_workflow.sh
# 完全な取引データ処理ワークフロー

# 設定
PROJECT_ID="fx-trading-dashboard"
DATASET="trading_data"
START_DATE=$(date -v-7d +%Y-%m-%d)  # 過去7日間

echo "========================================="
echo "データ処理開始: $(date)"
echo "========================================="

# 1. データ取得
echo "Step 1: データ取得中..."
echo "FXデータを取得..."
python3 fetch_fx_data.py --all --start $START_DATE --format csv

echo "米国株データを取得..."
python3 fetch_stock_data.py --us-stocks --start $START_DATE --format csv

echo "日本株データを取得..."
python3 fetch_stock_data.py --jp-stocks --start $START_DATE --format csv

# 2. データ統合（複数ファイルがある場合のみ）
echo "Step 2: データ統合チェック中..."
python3 consolidate_data.py --type all --min-files 2 --remove-duplicates

# 3. データサマリー表示
echo "========================================="
echo "データ取得完了サマリー"
echo "========================================="

echo "FXデータ:"
ls -lh data/fx/*.csv 2>/dev/null | wc -l | xargs echo "  ファイル数:"

echo "株式データ:"
ls -lh data/stocks/*.csv 2>/dev/null | wc -l | xargs echo "  ファイル数:"

echo "========================================="
echo "処理完了: $(date)"
echo "========================================="

# 4. BigQueryアップロード準備メッセージ
echo ""
echo "次のステップ:"
echo "1. GCPプロジェクトの設定:"
echo "   gcloud projects create $PROJECT_ID --name='FX Trading Dashboard'"
echo "   gcloud auth application-default login"
echo ""
echo "2. BigQueryへのアップロード:"
echo "   python3 upload_to_bigquery.py --type all --project-id $PROJECT_ID --dataset $DATASET --create-views"
echo ""
echo "3. Looker Studioでの可視化:"
echo "   https://lookerstudio.google.com/"
echo "========================================="