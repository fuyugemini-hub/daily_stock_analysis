#!/usr/bin/env python3
"""
Analysis Viewer Plugin - Standalone web server for viewing stock analysis history.

Usage:
    python plugins/analysis_viewer/server.py [--port 8002]
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from dotenv import load_dotenv
import uvicorn

load_dotenv(PROJECT_ROOT / '.env')

from src.storage import DatabaseManager

app = FastAPI(title="Analysis Viewer Plugin")

# HTML template embedded for standalone deployment
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>股票分析历史</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "PingFang SC", "Microsoft YaHei", sans-serif; }
        .score-high { background: linear-gradient(90deg, #22c55e 0%, #22c55e var(--score), #e5e7eb var(--score)); }
        .score-mid { background: linear-gradient(90deg, #eab308 0%, #eab308 var(--score), #e5e7eb var(--score)); }
        .score-low { background: linear-gradient(90deg, #ef4444 0%, #ef4444 var(--score), #e5e7eb var(--score)); }
        .modal { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.5); z-index: 50; }
        .modal.active { display: flex; }
    </style>
</head>
<body class="bg-gray-100 min-h-screen">
    <div class="container mx-auto px-4 py-8">
        <h1 class="text-3xl font-bold text-gray-800 mb-6">📊 股票分析历史</h1>

        <!-- Filters -->
        <div class="bg-white rounded-lg shadow p-4 mb-6 flex flex-wrap gap-4 items-center">
            <input type="text" id="searchInput" placeholder="搜索股票代码/名称..."
                   class="border rounded px-3 py-2 w-64 focus:outline-none focus:ring-2 focus:ring-blue-500">
            <select id="adviceFilter" class="border rounded px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500">
                <option value="">全部建议</option>
                <option value="买入">买入</option>
                <option value="持有">持有</option>
                <option value="卖出">卖出</option>
                <option value="观望">观望</option>
            </select>
            <select id="scoreFilter" class="border rounded px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500">
                <option value="">全部评分</option>
                <option value="high">高分 (≥70)</option>
                <option value="mid">中等 (40-69)</option>
                <option value="low">低分 (<40)</option>
            </select>
            <button onclick="loadData()" class="bg-blue-500 text-white px-4 py-2 rounded hover:bg-blue-600">
                🔄 刷新
            </button>
            <span id="recordCount" class="text-gray-500 ml-auto"></span>
        </div>

        <!-- Table -->
        <div class="bg-white rounded-lg shadow overflow-hidden">
            <div class="overflow-x-auto">
                <table class="w-full">
                    <thead class="bg-gray-50">
                        <tr>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">股票代码</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">股票名称</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">最新价格</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">日线走势</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">趋势预测</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">操作建议</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600 cursor-pointer hover:bg-gray-100" onclick="sortBy('sentiment_score')">评分 ↕</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">理想买点</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">止损位</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">止盈位</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-gray-600">分析时间</th>
                        </tr>
                    </thead>
                    <tbody id="tableBody" class="divide-y divide-gray-200">
                        <tr><td colspan="11" class="px-4 py-8 text-center text-gray-500">加载中...</td></tr>
                    </tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- Detail Modal -->
    <div id="detailModal" class="modal items-center justify-center p-4">
        <div class="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] overflow-y-auto">
            <div class="sticky top-0 bg-white border-b px-6 py-4 flex justify-between items-center">
                <h2 id="modalTitle" class="text-xl font-bold"></h2>
                <button onclick="closeModal()" class="text-gray-500 hover:text-gray-700 text-2xl">&times;</button>
            </div>
            <div id="modalContent" class="p-6"></div>
        </div>
    </div>

    <script>
        let allData = [];
        let filteredData = [];
        let sortField = 'sentiment_score';
        let sortAsc = false;

        async function loadData() {
            try {
                const res = await fetch('/api/analysis');
                const data = await res.json();
                allData = data.records || [];
                applyFilters();
            } catch (e) {
                document.getElementById('tableBody').innerHTML =
                    '<tr><td colspan="10" class="px-4 py-8 text-center text-red-500">加载失败: ' + e.message + '</td></tr>';
            }
        }

        function applyFilters() {
            const search = document.getElementById('searchInput').value.toLowerCase();
            const advice = document.getElementById('adviceFilter').value;
            const score = document.getElementById('scoreFilter').value;

            filteredData = allData.filter(r => {
                if (search && !r.code?.toLowerCase().includes(search) && !r.name?.toLowerCase().includes(search)) return false;
                if (advice && r.operation_advice !== advice) return false;
                if (score === 'high' && (r.sentiment_score || 0) < 70) return false;
                if (score === 'mid' && ((r.sentiment_score || 0) < 40 || (r.sentiment_score || 0) >= 70)) return false;
                if (score === 'low' && (r.sentiment_score || 0) >= 40) return false;
                return true;
            });

            sortData();
            renderTable();
        }

        function sortBy(field) {
            if (sortField === field) {
                sortAsc = !sortAsc;
            } else {
                sortField = field;
                sortAsc = true;
            }
            sortData();
            renderTable();
        }

        function sortData() {
            filteredData.sort((a, b) => {
                let va = a[sortField], vb = b[sortField];
                if (va == null) va = '';
                if (vb == null) vb = '';
                if (typeof va === 'number' && typeof vb === 'number') {
                    return sortAsc ? va - vb : vb - va;
                }
                return sortAsc ? String(va).localeCompare(String(vb)) : String(vb).localeCompare(String(va));
            });
        }

        function renderTable() {
            document.getElementById('recordCount').textContent = `共 ${filteredData.length} 只股票`;

            if (filteredData.length === 0) {
                document.getElementById('tableBody').innerHTML =
                    '<tr><td colspan="11" class="px-4 py-8 text-center text-gray-500">暂无数据</td></tr>';
                return;
            }

            document.getElementById('tableBody').innerHTML = filteredData.map((r, idx) => {
                const score = r.sentiment_score || 0;
                const scoreClass = score >= 70 ? 'score-high' : score >= 40 ? 'score-mid' : 'score-low';
                const advice = r.operation_advice || '';
                const adviceColor = /加仓|持有|买入/.test(advice) ? 'bg-green-100 text-green-800' :
                                    /卖出|减仓|清仓/.test(advice) ? 'bg-red-100 text-red-800' :
                                    /观望|关注/.test(advice) ? 'bg-yellow-100 text-yellow-800' :
                                    'bg-gray-100 text-gray-800';

                const trend = r.trend_prediction || '';
                const trendColor = /上涨|看涨|看多|bullish/i.test(trend) ? 'bg-green-100 text-green-800' :
                                   /下跌|看跌|看空|bearish/i.test(trend) ? 'bg-red-100 text-red-800' :
                                   /震荡|盘整|sideways|中性/i.test(trend) ? 'bg-yellow-100 text-yellow-800' :
                                   'bg-gray-100 text-gray-800';

                return `
                    <tr class="hover:bg-gray-50 cursor-pointer" onclick="showDetail(${r.id})">
                        <td class="px-4 py-3 font-mono text-blue-600">${r.code || '-'}</td>
                        <td class="px-4 py-3">${r.name || '-'}</td>
                        <td class="px-4 py-3 font-mono">${r.latest_price ? '¥' + r.latest_price.toFixed(2) : '-'}</td>
                        <td class="px-2 py-3"><canvas id="chart_${idx}" width="100" height="32" data-prices='${JSON.stringify(r.price_history || [])}'></canvas></td>
                        <td class="px-4 py-3"><span class="px-2 py-1 rounded text-sm ${trendColor}">${r.trend_prediction || '-'}</span></td>
                        <td class="px-4 py-3"><span class="px-2 py-1 rounded text-sm ${adviceColor}">${r.operation_advice || '-'}</span></td>
                        <td class="px-4 py-3">
                            <div class="w-20 h-6 rounded ${scoreClass} flex items-center justify-center text-sm font-medium" style="--score: ${score}%">
                                ${score}
                            </div>
                        </td>
                        <td class="px-4 py-3 text-sm text-green-700 font-mono">${r.ideal_buy ? '¥' + r.ideal_buy.toFixed(2) : '-'}</td>
                        <td class="px-4 py-3 text-sm text-red-700 font-mono">${r.stop_loss ? '¥' + r.stop_loss.toFixed(2) : '-'}</td>
                        <td class="px-4 py-3 text-sm text-yellow-700 font-mono">${r.take_profit ? '¥' + r.take_profit.toFixed(2) : '-'}</td>
                        <td class="px-4 py-3 text-sm text-gray-500">${r.created_at ? new Date(r.created_at).toLocaleString('zh-CN') : '-'}</td>
                    </tr>
                `;
            }).join('');

            // Draw sparkline charts
            filteredData.forEach((r, idx) => {
                const canvas = document.getElementById('chart_' + idx);
                if (canvas) drawSparkline(canvas);
            });
        }

        function drawSparkline(canvas) {
            const prices = JSON.parse(canvas.dataset.prices || '[]');
            if (prices.length < 2) return;

            const ctx = canvas.getContext('2d');
            const w = canvas.width, h = canvas.height;
            const min = Math.min(...prices), max = Math.max(...prices);
            const range = max - min || 1;
            const step = w / (prices.length - 1);

            // Determine color based on trend (red for up, green for down)
            const isUp = prices[prices.length - 1] >= prices[0];
            ctx.strokeStyle = isUp ? '#ef4444' : '#22c55e';
            ctx.lineWidth = 1.5;
            ctx.beginPath();

            prices.forEach((p, i) => {
                const x = i * step;
                const y = h - ((p - min) / range) * (h - 4) - 2;
                if (i === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            });
            ctx.stroke();
        }

        async function showDetail(id) {
            const record = allData.find(r => r.id === id);
            if (!record) return;

            document.getElementById('modalTitle').textContent = `${record.code} ${record.name || ''}`;
            document.getElementById('modalContent').innerHTML = `
                <div class="grid grid-cols-2 gap-4 mb-6">
                    <div class="bg-gray-50 p-4 rounded">
                        <div class="text-sm text-gray-500">评分</div>
                        <div class="text-3xl font-bold ${record.sentiment_score >= 70 ? 'text-green-600' : record.sentiment_score >= 40 ? 'text-yellow-600' : 'text-red-600'}">${record.sentiment_score || '-'}</div>
                    </div>
                    <div class="bg-gray-50 p-4 rounded">
                        <div class="text-sm text-gray-500">操作建议</div>
                        <div class="text-2xl font-bold">${record.operation_advice || '-'}</div>
                    </div>
                </div>
                <div class="space-y-4">
                    <div>
                        <div class="text-sm font-semibold text-gray-500 mb-1">趋势预测</div>
                        <div class="text-gray-800">${record.trend_prediction || '-'}</div>
                    </div>
                    <div>
                        <div class="text-sm font-semibold text-gray-500 mb-1">分析摘要</div>
                        <div class="text-gray-800 whitespace-pre-wrap">${record.analysis_summary || '-'}</div>
                    </div>
                    <div class="grid grid-cols-3 gap-4">
                        <div class="bg-green-50 p-3 rounded">
                            <div class="text-xs text-gray-500">理想买点</div>
                            <div class="font-mono font-bold text-green-700">${record.ideal_buy ? '¥' + record.ideal_buy.toFixed(2) : '-'}</div>
                        </div>
                        <div class="bg-red-50 p-3 rounded">
                            <div class="text-xs text-gray-500">止损位</div>
                            <div class="font-mono font-bold text-red-700">${record.stop_loss ? '¥' + record.stop_loss.toFixed(2) : '-'}</div>
                        </div>
                        <div class="bg-yellow-50 p-3 rounded">
                            <div class="text-xs text-gray-500">止盈位</div>
                            <div class="font-mono font-bold text-yellow-700">${record.take_profit ? '¥' + record.take_profit.toFixed(2) : '-'}</div>
                        </div>
                    </div>
                    <div>
                        <div class="text-sm font-semibold text-gray-500 mb-1">分析时间</div>
                        <div class="text-gray-600">${record.created_at ? new Date(record.created_at).toLocaleString('zh-CN') : '-'}</div>
                    </div>
                </div>
            `;
            document.getElementById('detailModal').classList.add('active');
        }

        function closeModal() {
            document.getElementById('detailModal').classList.remove('active');
        }

        document.getElementById('detailModal').addEventListener('click', e => {
            if (e.target.id === 'detailModal') closeModal();
        });

        document.getElementById('searchInput').addEventListener('input', applyFilters);
        document.getElementById('adviceFilter').addEventListener('change', applyFilters);
        document.getElementById('scoreFilter').addEventListener('change', applyFilters);

        loadData();
    </script>
</body>
</html>
'''


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML_TEMPLATE


@app.get("/api/analysis")
async def get_analysis():
    """Get latest analysis record for each stock with current price and history."""
    from datetime import datetime, timedelta
    db = DatabaseManager()
    try:
        records = db.get_analysis_history(limit=5000)
        # Filter out records older than 3 days
        cutoff_time = datetime.now() - timedelta(days=3)
        recent_records = []
        for r in records:
            if r.created_at:
                # Handle both datetime object and string
                if isinstance(r.created_at, datetime):
                    record_time = r.created_at
                else:
                    try:
                        record_time = datetime.fromisoformat(str(r.created_at).replace('Z', '+00:00').replace('+00:00', ''))
                    except ValueError:
                        record_time = datetime.strptime(str(r.created_at)[:19], '%Y-%m-%d %H:%M:%S')
                if record_time >= cutoff_time:
                    recent_records.append(r)
            else:
                recent_records.append(r)

        # Keep only the latest record for each stock code
        latest_by_code = {}
        for r in recent_records:
            if r.code not in latest_by_code:
                latest_by_code[r.code] = r

        # Build result with latest price and history from stock_daily
        result = []
        for code, r in latest_by_code.items():
            data = r.to_dict()
            # Get all available history data
            history = db.get_latest_data(code, days=60)
            if history:
                # Reverse to chronological order for chart
                data['price_history'] = [d.close for d in reversed(history)]
            else:
                data['price_history'] = []

            # Prefer realtime price from context_snapshot (captured at analysis time)
            # which reflects the actual price during intraday analysis.
            # Fall back to latest daily close only if snapshot price is unavailable.
            realtime_price = None
            try:
                import json
                if r.context_snapshot:
                    snap = json.loads(r.context_snapshot)
                    realtime_price = snap.get('realtime_quote', {}).get('price')
                    if realtime_price is None:
                        # Try alternate path used by older records
                        realtime_price = (
                            snap.get('enhanced_context', {}).get('realtime', {}).get('price')
                            or snap.get('realtime_quote_raw', {}).get('price')
                        )
            except Exception:
                pass

            data['latest_price'] = realtime_price if realtime_price is not None else (
                history[0].close if history else None
            )
            result.append(data)

        return {
            'records': result,
            'total': len(result)
        }
    except Exception as e:
        return JSONResponse(content={'error': str(e)}, status_code=500)


def main():
    parser = argparse.ArgumentParser(description='Analysis Viewer Plugin')
    parser.add_argument('--port', type=int, default=8002, help='Server port (default: 8002)')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Server host (default: 0.0.0.0)')
    args = parser.parse_args()

    print(f"🚀 Analysis Viewer running at http://localhost:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == '__main__':
    main()
