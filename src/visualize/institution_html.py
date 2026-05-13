"""生成单个机构的详情 HTML，含转入转出关系图、异常统计、度分布柱状图。"""

from typing import List, Dict, Optional
import json

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..data.models import Institution
from ..engine.anomaly_engine import AnomalyResult


# 机构等级→颜色映射
LEVEL_COLORS = {
    "province": "#e74c3c",
    "city": "#e67e22",
    "county": "#f1c40f",
    "township": "#27ae60",
    "unknown": "#95a5a6",
}


def generate_institution_html(
    institution_id: str,
    graph,
    anomalies: List[AnomalyResult],
    institutions: List[Institution],
    output_path: str,
) -> None:
    """生成单个机构的详情HTML。

    Args:
        institution_id: 机构ID
        graph: 转诊有向图
        anomalies: 异常检测结果列表
        institutions: 机构信息列表
        output_path: 输出HTML文件路径
    """
    # 建立机构ID→Institution映射
    inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

    # 获取机构信息
    inst = inst_map.get(institution_id)
    if not inst:
        raise ValueError(f"机构ID不存在: {institution_id}")

    # 基本信息
    in_degree = graph.in_degree(institution_id)
    out_degree = graph.out_degree(institution_id)

    # 获取转入/转出邻居及权重
    in_neighbors = {}  # {source_id: weight}
    out_neighbors = {}  # {target_id: weight}

    for source, target, data in graph.in_edges(institution_id, data=True):
        in_neighbors[source] = data.get("weight", 1)

    for source, target, data in graph.out_edges(institution_id, data=True):
        out_neighbors[target] = data.get("weight", 1)

    # 获取该机构的异常记录
    inst_anomalies = [a for a in anomalies if a.institution_id == institution_id]

    # 异常类型分布
    anomaly_counts = {}
    for a in inst_anomalies:
        anomaly_counts[a.anomaly_type] = anomaly_counts.get(a.anomaly_type, 0) + 1

    # TOP转入/转出机构
    top_in = sorted(in_neighbors.items(), key=lambda x: x[1], reverse=True)[:10]
    top_out = sorted(out_neighbors.items(), key=lambda x: x[1], reverse=True)[:10]

    # 构建节点数据（用于pyvis子图）
    nodes_data = []
    nodes_data.append({
        "id": institution_id,
        "name": inst.name,
        "level": inst.level,
        "is_center": True,
        "in_degree": in_degree,
        "out_degree": out_degree,
    })

    for nid in in_neighbors.keys():
        if nid not in inst_map:
            continue
        neighbor = inst_map[nid]
        nodes_data.append({
            "id": nid,
            "name": neighbor.name,
            "level": neighbor.level,
            "is_center": False,
            "in_degree": graph.in_degree(nid),
            "out_degree": graph.out_degree(nid),
        })

    for nid in out_neighbors.keys():
        if nid not in inst_map:
            continue
        if nid not in [n["id"] for n in nodes_data]:
            neighbor = inst_map[nid]
            nodes_data.append({
                "id": nid,
                "name": neighbor.name,
                "level": neighbor.level,
                "is_center": False,
                "in_degree": graph.in_degree(nid),
                "out_degree": graph.out_degree(nid),
            })

    # 构建边数据
    edges_data = []
    for source, target, data in graph.in_edges(institution_id, data=True):
        edges_data.append({
            "source": source,
            "target": target,
            "weight": data.get("weight", 1),
        })
    for source, target, data in graph.out_edges(institution_id, data=True):
        edges_data.append({
            "source": source,
            "target": target,
            "weight": data.get("weight", 1),
        })

    # 准备pyvis配置
    pyvis_config = {
        "nodes": nodes_data,
        "edges": edges_data,
        "center_id": institution_id,
    }

    # 度分布数据（当前机构与邻居的对比）
    degree_chart_data = []
    for node in nodes_data:
        degree_chart_data.append({
            "name": node["name"],
            "in_degree": node["in_degree"],
            "out_degree": node["out_degree"],
            "total": node["in_degree"] + node["out_degree"],
        })

    # ECharts 配置
    bar_chart_options = {
        "title": {
            "text": "相关机构度分布",
            "left": "center",
            "top": 10,
            "textStyle": {"fontSize": 14, "fontWeight": "bold"},
        },
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": "3%", "right": "4%", "bottom": "3%", "containLabel": True},
        "xAxis": {
            "type": "category",
            "data": [item["name"][:8] for item in degree_chart_data],
            "axisLabel": {"rotate": 45, "fontSize": 10},
        },
        "yAxis": {"type": "value", "name": "度数"},
        "series": [
            {
                "name": "转入度",
                "type": "bar",
                "stack": "total",
                "data": [item["in_degree"] for item in degree_chart_data],
                "itemStyle": {"color": "#3498db"},
            },
            {
                "name": "转出度",
                "type": "bar",
                "stack": "total",
                "data": [item["out_degree"] for item in degree_chart_data],
                "itemStyle": {"color": "#e74c3c"},
            },
        ],
    }

    # 异常类型分布饼图
    pie_chart_options = {
        "title": {
            "text": "异常类型分布",
            "left": "center",
            "top": 10,
            "textStyle": {"fontSize": 14, "fontWeight": "bold"},
        },
        "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
        "series": [{
            "type": "pie",
            "radius": "50%",
            "center": ["50%", "50%"],
            "data": [
                {"name": atype, "value": count}
                for atype, count in anomaly_counts.items()
            ],
            "emphasis": {
                "itemStyle": {"shadowBlur": 10, "shadowColor": "rgba(0,0,0,0.5)"}
            },
        }],
    }

    # 生成HTML
    html = _generate_institution_html_inline(
        institution=inst,
        in_degree=in_degree,
        out_degree=out_degree,
        in_neighbors=in_neighbors,
        out_neighbors=out_neighbors,
        top_in=top_in,
        top_out=top_out,
        inst_map=inst_map,
        anomalies=inst_anomalies,
        anomaly_counts=anomaly_counts,
        pyvis_config=pyvis_config,
        bar_chart_options=bar_chart_options,
        pie_chart_options=pie_chart_options,
    )

    # 写入文件
    output_file = type('path', (), {'parent': type('obj', (), {'mkdir': lambda s, p: None})()})()
    from pathlib import Path
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html)


def _generate_institution_html_inline(
    institution,
    in_degree,
    out_degree,
    in_neighbors,
    out_neighbors,
    top_in,
    top_out,
    inst_map,
    anomalies,
    anomaly_counts,
    pyvis_config,
    bar_chart_options,
    pie_chart_options,
) -> str:
    """生成机构详情HTML（内联模式）。"""
    # 转入邻居表格行
    in_rows = ""
    for i, (nid, weight) in enumerate(top_in, 1):
        neighbor = inst_map.get(nid)
        name = neighbor.name if neighbor else nid
        level = neighbor.level if neighbor else "unknown"
        in_rows += f"<tr><td>{i}</td><td>{name}</td><td>{level}</td><td>{weight}</td></tr>"

    # 转出邻居表格行
    out_rows = ""
    for i, (nid, weight) in enumerate(top_out, 1):
        neighbor = inst_map.get(nid)
        name = neighbor.name if neighbor else nid
        level = neighbor.level if neighbor else "unknown"
        out_rows += f"<tr><td>{i}</td><td>{name}</td><td>{level}</td><td>{weight}</td></tr>"

    # 异常记录行
    anomaly_rows = ""
    for a in anomalies[:20]:
        anomaly_rows += f"""<tr>
            <td>{a.anomaly_type}</td>
            <td>{a.patient_id or "-"}</td>
            <td>{a.description[:60]}{"..." if len(a.description) > 60 else ""}</td>
        </tr>"""

    pyvis_json = json.dumps(pyvis_config, ensure_ascii=False)
    bar_options_json = json.dumps(bar_chart_options, ensure_ascii=False)
    pie_options_json = json.dumps(pie_chart_options, ensure_ascii=False)

    level_color = LEVEL_COLORS.get(institution.level, LEVEL_COLORS["unknown"])

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>机构详情 - {institution.name}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{
            background: linear-gradient(135deg, {level_color} 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }}
        .header h1 {{ margin: 0 0 10px 0; font-size: 28px; }}
        .header .subtitle {{ opacity: 0.9; margin-bottom: 20px; }}
        .stats-row {{
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
        }}
        .stat-card {{
            background: rgba(255,255,255,0.2);
            padding: 15px 25px;
            border-radius: 8px;
            text-align: center;
            min-width: 120px;
        }}
        .stat-value {{ font-size: 32px; font-weight: bold; }}
        .stat-label {{ font-size: 14px; opacity: 0.9; }}
        .content-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 20px;
        }}
        .card {{
            background: white;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .card h3 {{
            margin-top: 0;
            padding-bottom: 10px;
            border-bottom: 1px solid #eee;
            color: #333;
        }}
        .card h3 .badge {{
            font-size: 14px;
            background: #3498db;
            color: white;
            padding: 2px 10px;
            border-radius: 10px;
            margin-left: 10px;
        }}
        table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
        th {{ background: #f8f9fa; padding: 12px 8px; text-align: left; font-weight: 600; border-bottom: 2px solid #dee2e6; }}
        td {{ padding: 10px 8px; border-bottom: 1px solid #eee; }}
        tr:hover {{ background-color: #f8f9fa; }}
        .chart-container {{ height: 300px; }}
        .full-width {{ grid-column: 1 / -1; }}
        .anomaly-badge {{
            display: inline-block;
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 12px;
            color: white;
        }}
        .anomaly-bypass {{ background: #e74c3c; }}
        .anomaly-blockage {{ background: #e67e22; }}
        .anomaly-blackhole {{ background: #9b59b6; }}
        .anomaly-pingpong {{ background: #3498db; }}
        .back-link {{
            display: inline-block;
            margin-bottom: 15px;
            color: #3498db;
            text-decoration: none;
        }}
        .back-link:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <div class="container">
        <a href="index.html" class="back-link">← 返回总览</a>

        <div class="header">
            <h1>{institution.name}</h1>
            <p class="subtitle">机构ID: {institution.id} | 等级: {institution.level}</p>
            <div class="stats-row">
                <div class="stat-card">
                    <div class="stat-value">{in_degree}</div>
                    <div class="stat-label">转入次数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{out_degree}</div>
                    <div class="stat-label">转出次数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{len(anomalies)}</div>
                    <div class="stat-label">异常记录数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{len(in_neighbors)}</div>
                    <div class="stat-label">转入机构数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{len(out_neighbors)}</div>
                    <div class="stat-label">转出机构数</div>
                </div>
            </div>
        </div>

        <div class="content-grid">
            <div class="card">
                <h3>TOP 转入机构 <span class="badge">{len(in_neighbors)}</span></h3>
                <table>
                    <thead>
                        <tr><th>#</th><th>机构名称</th><th>等级</th><th>转入次数</th></tr>
                    </thead>
                    <tbody>
                        {in_rows if in_rows else "<tr><td colspan='4'>无转入记录</td></tr>"}
                    </tbody>
                </table>
            </div>

            <div class="card">
                <h3>TOP 转出机构 <span class="badge">{len(out_neighbors)}</span></h3>
                <table>
                    <thead>
                        <tr><th>#</th><th>机构名称</th><th>等级</th><th>转出次数</th></tr>
                    </thead>
                    <tbody>
                        {out_rows if out_rows else "<tr><td colspan='4'>无转出记录</td></tr>"}
                    </tbody>
                </table>
            </div>

            <div class="card">
                <h3>异常类型分布</h3>
                <div id="pie-chart" class="chart-container"></div>
            </div>

            <div class="card">
                <h3>相关机构度分布</h3>
                <div id="bar-chart" class="chart-container"></div>
            </div>

            <div class="card full-width">
                <h3>异常记录 <span class="badge">{len(anomalies)}</span></h3>
                <table>
                    <thead>
                        <tr><th>异常类型</th><th>患者ID</th><th>描述</th></tr>
                    </thead>
                    <tbody>
                        {anomaly_rows if anomaly_rows else "<tr><td colspan='3'>无异常记录</td></tr>"}
                    </tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        // 初始化饼图
        var pieChart = echarts.init(document.getElementById('pie-chart'));
        pieChart.setOption({pie_options_json});

        // 初始化柱状图
        var barChart = echarts.init(document.getElementById('bar-chart'));
        barChart.setOption({bar_options_json});

        // 响应式
        window.addEventListener('resize', function() {{
            pieChart.resize();
            barChart.resize();
        }});
    </script>
</body>
</html>"""