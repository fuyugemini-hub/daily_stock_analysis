#!/bin/bash
# Daily stock analysis + screenshot push to Feishu
# Used by crontab: 0 12,18 * * 1-5

set -e

PROJECT_DIR="/Users/fuhanglei/stock_analysis"
VENV="$PROJECT_DIR/venv/bin/activate"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/daily_analysis_$(date +%Y%m%d_%H%M%S).log"

mkdir -p "$LOG_DIR"

source "$VENV"
cd "$PROJECT_DIR"

echo "=== Analysis started at $(date) ===" >> "$LOG_FILE"

# Step 1: Run full analysis (no market review, no notification)
python main.py --no-market-review --no-notify >> "$LOG_FILE" 2>&1

# Step 2: Screenshot + push to Feishu
python scripts/send_screenshot_to_feishu.py >> "$LOG_FILE" 2>&1

echo "=== Completed at $(date) ===" >> "$LOG_FILE"

# Clean up logs older than 30 days
find "$LOG_DIR" -name "daily_analysis_*.log" -mtime +30 -delete 2>/dev/null || true
