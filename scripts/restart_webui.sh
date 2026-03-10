#!/bin/bash
# Restart WebUI server

PROJECT_DIR="/Users/fuhanglei/stock_analysis"
VENV="$PROJECT_DIR/venv/bin/activate"
PORT=8000

echo "Stopping WebUI on port $PORT..."
lsof -ti :$PORT | xargs kill -9 2>/dev/null

sleep 1

echo "Starting WebUI..."
source "$VENV"
cd "$PROJECT_DIR"
nohup python webui.py > logs/webui.log 2>&1 &

sleep 3

if curl -s -o /dev/null -w "" http://127.0.0.1:$PORT/; then
    echo "WebUI started: http://127.0.0.1:$PORT/"
else
    echo "WebUI failed to start, check logs/webui.log"
    exit 1
fi
