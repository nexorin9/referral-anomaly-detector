"""用 Jinja2 模板生成异常报告 HTML 页面。"""

import json
from pathlib import Path
from typing import List, Dict, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..data.models import Institution
from ..engine.anomaly_engine import AnomalyResult


# 异常类型→中文名称映射
ANOMALY_TYPE_NAMES = {
    "bypass": "上转绕行",
    "blockage": "下转截流",
    "blackhole": "回转黑洞",
    "pingpong": "高频往复",
}

# 异常类型→颜色映射（用于图表）
ANOMALY_COLORS = {
    "bypass": "#e74c3c",
    "blockage": "#e67e22",
    "blackhole": "#9b59b6",
    "pingpong": "#3498db",
}


def generate_anomaly_html(
    anomalies: List[AnomalyResult],
    institutions: List[Institution],
    output_path: str,
    title: str = "医联体转诊异常检测报告",
) -> None:
    """生成异常报告 HTML 页面。

    Args:
        anomalies: 异常检测结果列表
        institutions: 机构信息列表
        output_path: 输出HTML文件路径
        title: 报告标题
    """
    # 建立机构ID→Institution映射
    inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

    # 统计各类异常数量
    anomaly_counts = {}
    for anomaly in anomalies:
        atype = anomaly.anomaly_type
        anomaly_counts[atype] = anomaly_counts.get(atype, 0) + 1

    # 为饼图准备数据
    pie_data = []
    for atype, count in anomaly_counts.items():
        pie_data.append({
            "name": ANOMALY_TYPE_NAMES.get(atype, atype),
            "value": count,
            "color": ANOMALY_COLORS.get(atype, "#95a5a6"),
        })

    # TOP异常机构（按异常数量排序）
    institution_anomaly_counts: Dict[str, int] = {}
    for anomaly in anomalies:
        inst_id = anomaly.institution_id
        institution_anomaly_counts[inst_id] = institution_anomaly_counts.get(inst_id, 0) + 1

    top_anomaly_institutions = sorted(
        institution_anomaly_counts.items(),
        key=lambda x: x[1],
        reverse=True
    )[:10]

    top_institution_data = []
    for inst_id, count in top_anomaly_institutions:
        inst = inst_map.get(inst_id)
        top_institution_data.append({
            "id": inst_id,
            "name": inst.name if inst else inst_id,
            "level": inst.level if inst else "unknown",
            "count": count,
        })

    # 异常记录明细（按类型分组，每组最多显示50条）
    anomaly_details_by_type: Dict[str, List[Dict]] = {}
    for anomaly in anomalies:
        atype = anomaly.anomaly_type
        if atype not in anomaly_details_by_type:
            anomaly_details_by_type[atype] = []

        inst = inst_map.get(anomaly.institution_id)
        anomaly_details_by_type[atype].append({
            "institution_id": anomaly.institution_id,
            "institution_name": inst.name if inst else anomaly.institution_id,
            "institution_level": inst.level if inst else "unknown",
            "patient_id": anomaly.patient_id or "-",
            "description": anomaly.description,
            "severity": anomaly.severity or "-",
        })

    # 准备ECharts饼图配置
    pie_chart_options = {
        "title": {
            "text": "异常类型分布",
            "left": "center",
            "top": 10,
            "textStyle": {
                "fontSize": 16,
                "fontWeight": "bold",
            }
        },
        "tooltip": {
            "trigger": "item",
            "formatter": "{b}: {c} ({d}%)",
        },
        "legend": {
            "orient": "horizontal",
            "bottom": 10,
            "data": [item["name"] for item in pie_data],
        },
        "series": [{
            "name": "异常类型",
            "type": "pie",
            "radius": "60%",
            "center": ["50%", "50%"],
            "data": [
                {"name": item["name"], "value": item["value"], "itemStyle": {"color": item["color"]}}
                for item in pie_data
            ],
            "emphasis": {
                "itemStyle": {
                    "shadowBlur": 10,
                    "shadowOffsetX": 0,
                    "shadowColor": "rgba(0, 0, 0, 0.5)",
                }
            },
            "label": {
                "formatter": "{b}: {c}",
            },
        }],
    }

    # 准备柱状图配置（TOP机构异常数）
    bar_chart_options = {
        "title": {
            "text": "TOP10 异常机构",
            "left": "center",
            "top": 10,
            "textStyle": {
                "fontSize": 16,
                "fontWeight": "bold",
            }
        },
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
        },
        "grid": {
            "left": "3%",
            "right": "4%",
            "bottom": "3%",
            "containLabel": True,
        },
        "xAxis": {
            "type": "value",
            "name": "异常数量",
        },
        "yAxis": {
            "type": "category",
            "data": [item["name"] for item in top_institution_data],
            "inverse": True,
        },
        "series": [{
            "name": "异常数量",
            "type": "bar",
            "data": [item["count"] for item in top_institution_data],
            "itemStyle": {
                "color": "#3498db",
            },
            "label": {
                "show": True,
                "position": "right",
            },
        }],
    }

    # 获取模板目录
    template_dir = Path(__file__).parent.parent.parent / "templates"
    if template_dir.exists():
        env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(["html", "xml"]),
        )
    else:
        # 如果模板目录不存在，使用内联模板
        env = None

    # 准备传递给模板的数据
    template_data = {
        "title": title,
        "total_anomalies": len(anomalies),
        "anomaly_counts": anomaly_counts,
        "pie_chart_options": json.dumps(pie_chart_options, ensure_ascii=False),
        "bar_chart_options": json.dumps(bar_chart_options, ensure_ascii=False),
        "top_institution_data": top_institution_data,
        "anomaly_details_by_type": anomaly_details_by_type,
        "anomaly_type_names": ANOMALY_TYPE_NAMES,
        "anomaly_colors": ANOMALY_COLORS,
    }

    if env is not None:
        try:
            template = env.get_template("anomaly_report.html")
            html_content = template.render(**template_data)
        except Exception:
            # 模板不存在，使用内联生成
            html_content = _generate_inline_html(template_data)
    else:
        html_content = _generate_inline_html(template_data)

    # 写入文件
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)


def _generate_inline_html(data: Dict) -> str:
    """生成内联HTML（当模板文件不存在时使用）。"""
    # 构建异常明细表格HTML
    details_html = ""
    for atype, details in data["anomaly_details_by_type"].items():
        type_name = data["anomaly_type_names"].get(atype, atype)
        color = data["anomaly_colors"].get(atype, "#95a5a6")

        # 每种类型最多显示50条
        display_details = details[:50]

        rows_html = ""
        for i, item in enumerate(display_details, 1):
            rows_html += f"""
            <tr>
                <td>{i}</td>
                <td>{item['institution_name']}</td>
                <td>{item['institution_level']}</td>
                <td>{item['patient_id']}</td>
                <td>{item['description'][:80]}{'...' if len(item['description']) > 80 else ''}</td>
                <td>{item['severity']}</td>
            </tr>
            """

        if len(details) > 50:
            rows_html += f"""
            <tr class="more-row">
                <td colspan="6">... 还有 {len(details) - 50} 条记录</td>
            </tr>
            """

        details_html += f"""
        <div class="anomaly-section" style="border-left: 4px solid {color};">
            <h3 style="color: {color};">{type_name} ({len(details)} 条)</h3>
            <table class="anomaly-table">
                <thead>
                    <tr>
                        <th>#</th>
                        <th>机构名称</th>
                        <th>等级</th>
                        <th>患者ID</th>
                        <th>描述</th>
                        <th>严重程度</th>
                    </tr>
                </thead>
                <tbody>
                    {rows_html}
                </tbody>
            </table>
        </div>
        """

    # 构建饼图数据
    pie_items = []
    for atype, count in data["anomaly_counts"].items():
        name = data["anomaly_type_names"].get(atype, atype)
        color = data["anomaly_colors"].get(atype, "#95a5a6")
        pie_items.append(f'{{name:"{name}",value:{count},itemStyle:{{color:"{color}"}}}}')

    # 构建柱状图数据
    bar_names = json.dumps([item["name"] for item in data["top_institution_data"]], ensure_ascii=False)
    bar_values = [item["count"] for item in data["top_institution_data"]]

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{data['title']}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }}
        .header h1 {{ margin: 0 0 10px 0; }}
        .header .stats {{
            display: flex;
            gap: 30px;
            margin-top: 15px;
        }}
        .header .stat {{
            text-align: center;
        }}
        .header .stat-value {{
            font-size: 28px;
            font-weight: bold;
        }}
        .header .stat-label {{
            font-size: 14px;
            opacity: 0.9;
        }}
        .charts-row {{
            display: flex;
            gap: 20px;
            margin-bottom: 20px;
        }}
        .chart-container {{
            background: white;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .chart-container.flex-1 {{ flex: 1; }}
        #pie-chart {{ height: 300px; }}
        #bar-chart {{ height: 300px; }}
        .anomaly-section {{
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .anomaly-section h3 {{
            margin-top: 0;
            padding-bottom: 10px;
            border-bottom: 1px solid #eee;
        }}
        .anomaly-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
        }}
        .anomaly-table th {{
            background-color: #f8f9fa;
            padding: 12px 8px;
            text-align: left;
            font-weight: 600;
            border-bottom: 2px solid #dee2e6;
        }}
        .anomaly-table td {{
            padding: 10px 8px;
            border-bottom: 1px solid #eee;
        }}
        .anomaly-table tr:hover {{
            background-color: #f8f9fa;
        }}
        .more-row td {{
            text-align: center;
            color: #999;
            font-style: italic;
        }}
        .filter-bar {{
            background: white;
            border-radius: 10px;
            padding: 15px 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .filter-bar label {{
            margin-right: 20px;
            font-weight: 500;
        }}
        .filter-bar select {{
            padding: 8px 12px;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{data['title']}</h1>
            <p>医联体转诊异常行为检测系统</p>
            <div class="stats">
                <div class="stat">
                    <div class="stat-value">{data['total_anomalies']}</div>
                    <div class="stat-label">异常总数</div>
                </div>
                {"".join([
                    f'<div class="stat"><div class="stat-value">{count}</div><div class="stat-label">{data["anomaly_type_names"].get(atype, atype)}</div></div>'
                    for atype, count in data["anomaly_counts"].items()
                ])}
            </div>
        </div>

        <div class="filter-bar">
            <label>异常类型筛选：</label>
            <select id="type-filter" onchange="filterTable()">
                <option value="all">全部</option>
                {"".join([
                    f'<option value="{atype}">{data["anomaly_type_names"].get(atype, atype)}</option>'
                    for atype in data["anomaly_counts"].keys()
                ])}
            </select>
        </div>

        <div class="charts-row">
            <div class="chart-container flex-1">
                <div id="pie-chart"></div>
            </div>
            <div class="chart-container flex-1">
                <div id="bar-chart"></div>
            </div>
        </div>

        {details_html}
    </div>

    <script>
        // 初始化饼图
        var pieChart = echarts.init(document.getElementById('pie-chart'));
        pieChart.setOption({data["pie_chart_options"]});

        // 初始化柱状图
        var barChart = echarts.init(document.getElementById('bar-chart'));
        barChart.setOption({data["bar_chart_options"]});

        // 响应式调整
        window.addEventListener('resize', function() {{
            pieChart.resize();
            barChart.resize();
        }});

        // 表格筛选功能
        function filterTable() {{
            var filterValue = document.getElementById('type-filter').value;
            var sections = document.querySelectorAll('.anomaly-section');
            sections.forEach(function(section) {{
                if (filterValue === 'all') {{
                    section.style.display = 'block';
                }} else {{
                    var h3 = section.querySelector('h3');
                    if (h3 && h3.textContent.indexOf(filterValue) !== -1) {{
                        section.style.display = 'block';
                    }} else {{
                        section.style.display = 'none';
                    }}
                }}
            }});
        }}
    </script>
</body>
</html>"""
    return html