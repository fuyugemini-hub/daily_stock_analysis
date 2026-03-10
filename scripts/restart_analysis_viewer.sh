#!/bin/bash
# Restart Analysis Viewer plugin server

PROJECT_DIR="/Users/fuhanglei/stock_analysis"
VENV="$PROJECT_DIR/venv/bin/activate"
PORT=8002

echo "Stopping Analysis Viewer on port $PORT..."
lsof -ti :$PORT | xargs kill -9 2>/dev/null

sleep 1

echo "Starting Analysis Viewer..."
source "$VENV"
cd "$PROJECT_DIR"
nohup python plugins/analysis_viewer/server.py > logs/analysis_viewer.log 2>&1 &

sleep 2

if curl -s -o /dev/null -w "" http://127.0.0.1:$PORT/; then
    echo "Analysis Viewer started: http://127.0.0.1:$PORT/"
else
    echo "Analysis Viewer failed to start, check logs/analysis_viewer.log"
    exit 1
fi
