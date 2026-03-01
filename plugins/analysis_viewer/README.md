# Analysis Viewer Plugin

独立的股票分析历史查看器，以表格形式展示数据库中所有分析过的股票。

## 功能

- 表格展示：股票代码、名称、最新价格、趋势预测、操作建议、评分、聚集点位、分析摘要
- 搜索过滤：按股票代码/名称搜索
- 筛选功能：按操作建议、评分区间筛选
- 排序功能：点击表头排序
- 详情弹窗：点击行查看完整分析详情
- 分页展示：每页 20 条记录

## 使用方法

```bash
# 激活虚拟环境
source venv/bin/activate

# 启动服务（默认端口 8002）
python plugins/analysis_viewer/server.py

# 指定端口
python plugins/analysis_viewer/server.py --port 8003
```

访问 http://localhost:8002 查看分析历史。

## 依赖

使用项目现有依赖，无需额外安装：
- Flask
- python-dotenv
- SQLAlchemy (via src/storage.py)
