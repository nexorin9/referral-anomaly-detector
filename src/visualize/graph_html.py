"""用 pyvis 生成交互式转诊关系网络图。"""

from typing import Dict, List, Optional, Set
import networkx as nx

# pyvis 可能未安装，尝试导入
try:
    from pyvis.network import Network
except ImportError:
    Network = None

from ..data.models import Institution
from ..engine.anomaly_engine import AnomalyResult


# 机构等级→颜色映射（省级=红/市级=橙/县级=黄/基层=绿）
LEVEL_COLORS = {
    "province": "#e74c3c",   # 红色
    "city": "#e67e22",       # 橙色
    "county": "#f1c40f",     # 黄色
    "township": "#27ae60",   # 绿色
    "unknown": "#95a5a6",     # 灰色
}

# 异常类型→颜色映射
ANOMALY_COLORS = {
    "bypass": "#e74c3c",
    "blockage": "#e67e22",
    "blackhole": "#9b59b6",
    "pingpong": "#3498db",
}


def generate_graph_html(
    graph: nx.DiGraph,
    institutions: List[Institution],
    output_path: str,
    anomaly_results: Optional[List[AnomalyResult]] = None,
    highlight_institution: Optional[str] = None,
) -> None:
    """生成交互式转诊关系网络图。

    Args:
        graph: 转诊有向图
        institutions: 机构信息列表
        output_path: 输出HTML文件路径
        anomaly_results: 异常检测结果（可选，用于高亮异常节点）
        highlight_institution: 需要高亮的机构ID（可选）
    """
    if Network is None:
        raise ImportError("pyvis 未安装，请运行: pip install pyvis")

    # 建立机构ID→Institution映射
    inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

    # 建立异常机构→类型映射
    anomaly_institutions: Dict[str, Set[str]] = {}
    if anomaly_results:
        for r in anomaly_results:
            if r.anomaly_type not in anomaly_institutions:
                anomaly_institutions[r.anomaly_type] = set()
            anomaly_institutions[r.anomaly_type].add(r.institution_id)

    # 计算节点大小（按度）
    max_degree = max(graph.in_degree(n) + graph.out_degree(n) for n in graph.nodes()) or 1

    # 创建 pyvis 网络
    net = Network(
        height="750px",
        width="100%",
        bgcolor="#ffffff",
        font_color="#333333",
        directed=True,
        layout=True,
        filter_menu=True,
        select_menu=True,
    )

    # 配置物理引擎
    net.set_options("""
    {
      "nodes": {
        "borderWidth": 2,
        "borderWidthSelected": 4,
        "font": {
          "size": 14,
          "face": "arial"
        }
      },
      "edges": {
        "color": {
          "inherit": "both"
        },
        "arrows": {
          "to": {
            "enabled": true,
            "scaleFactor": 0.5
          }
        },
        "smooth": {
          "enabled": true,
          "type": "curvedCW",
          "roundness": 0.1
        }
      },
      "physics": {
        "forceAtlas2Based": {
          "gravitationalConstant": -50,
          "centralGravity": 0.01,
          "springLength": 150,
          "springConstant": 0.08
        },
        "maxVelocity": 50,
        "solver": "forceAtlas2Based",
        "stabilization": {
          "enabled": true,
          "iterations": 200,
          "updateInterval": 25
        }
      }
    }
    """)

    # 添加节点
    for node_id in graph.nodes():
        # 获取机构信息
        inst = inst_map.get(node_id)
        level = inst.level if inst else "unknown"
        name = inst.name if inst else node_id

        # 确定节点颜色
        node_color = LEVEL_COLORS.get(level, LEVEL_COLORS["unknown"])

        # 检查是否为异常节点
        is_anomaly = False
        anomaly_types = []
        if anomaly_results:
            for r in anomaly_results:
                if r.institution_id == node_id:
                    is_anomaly = True
                    if r.anomaly_type not in anomaly_types:
                        anomaly_types.append(r.anomaly_type)

        # 高亮显示
        if highlight_institution and node_id == highlight_institution:
            border_color = "#000000"
            border_width = 6
        elif is_anomaly:
            # 异常节点用红色边框
            border_color = "#e74c3c"
            border_width = 4
        else:
            border_color = "#cccccc"
            border_width = 2

        # 计算节点大小（最小15，最大60）
        degree = graph.in_degree(node_id) + graph.out_degree(node_id)
        node_size = 15 + (degree / max_degree) * 45

        # 构建title（鼠标悬停提示）
        in_deg = graph.in_degree(node_id)
        out_deg = graph.out_degree(node_id)
        title = f"{name} ({node_id})\n等级: {level}\n转入: {in_deg}\n转出: {out_deg}"
        if anomaly_types:
            title += f"\n异常类型: {', '.join(anomaly_types)}"

        # 添加节点
        net.add_node(
            node_id,
            label=name,
            title=title,
            color={
                "background": node_color,
                "border": border_color,
            },
            size=node_size,
            borderWidth=border_width,
        )

    # 添加边
    for source, target, data in graph.edges(data=True):
        weight = data.get("weight", 1)

        # 边宽度（最小1，最大10）
        edge_width = min(1 + weight * 0.3, 10)

        # 边颜色（如果两端都是异常节点，用红色）
        edge_color = "#cccccc"
        if anomaly_results:
            src_anomaly = any(r.institution_id == source for r in anomaly_results)
            tgt_anomaly = any(r.institution_id == target for r in anomaly_results)
            if src_anomaly and tgt_anomaly:
                edge_color = "#e74c3c"

        # 边title
        edge_title = f"转诊次数: {weight}"

        net.add_edge(
            source,
            target,
            value=weight,
            title=edge_title,
            color=edge_color,
            width=edge_width,
        )

    # 保存HTML文件
    net.save_graph(output_path)


def generate_subgraph_html(
    graph: nx.DiGraph,
    center_institution_id: str,
    institutions: List[Institution],
    depth: int = 1,
    output_path: Optional[str] = None,
) -> str:
    """生成以特定机构为中心的子图HTML。

    Args:
        graph: 完整转诊有向图
        center_institution_id: 中心机构ID
        institutions: 机构信息列表
        depth: 扩展深度（默认1，跳出直接邻居）
        output_path: 输出HTML文件路径（可选）

    Returns:
        生成的HTML文件路径（如果指定了output_path）
    """
    if Network is None:
        raise ImportError("pyvis 未安装，请运行: pip install pyvis")

    # 建立机构ID→Institution映射
    inst_map: Dict[str, Institution] = {inst.id: inst for inst in institutions}

    # BFS获取子图节点
    subgraph_nodes = {center_institution_id}
    current_level = {center_institution_id}

    for _ in range(depth):
        next_level = set()
        for node in current_level:
            # 转入和转出邻居
            for pred in graph.predecessors(node):
                next_level.add(pred)
            for succ in graph.successors(node):
                next_level.add(succ)
        subgraph_nodes.update(next_level)
        current_level = next_level

    # 创建子图
    subgraph = graph.subgraph(subgraph_nodes).copy()

    # 创建pyvis网络
    net = Network(
        height="600px",
        width="100%",
        bgcolor="#ffffff",
        font_color="#333333",
        directed=True,
        layout=True,
    )

    # 添加节点
    max_degree = max(subgraph.in_degree(n) + subgraph.out_degree(n) for n in subgraph.nodes()) or 1

    for node_id in subgraph.nodes():
        inst = inst_map.get(node_id)
        level = inst.level if inst else "unknown"
        name = inst.name if inst else node_id

        node_color = LEVEL_COLORS.get(level, LEVEL_COLORS["unknown"])

        # 中心节点特殊标记
        if node_id == center_institution_id:
            border_color = "#000000"
            border_width = 6
            node_size = 40
        else:
            border_color = "#cccccc"
            border_width = 2
            degree = subgraph.in_degree(node_id) + subgraph.out_degree(node_id)
            node_size = 15 + (degree / max_degree) * 25

        in_deg = subgraph.in_degree(node_id)
        out_deg = subgraph.out_degree(node_id)
        title = f"{name} ({node_id})\n等级: {level}\n转入: {in_deg}\n转出: {out_deg}"

        net.add_node(
            node_id,
            label=name,
            title=title,
            color={
                "background": node_color,
                "border": border_color,
            },
            size=node_size,
            borderWidth=border_width,
        )

    # 添加边
    for source, target, data in subgraph.edges(data=True):
        weight = data.get("weight", 1)
        edge_width = min(1 + weight * 0.3, 6)

        # 中心节点相关的边高亮
        if source == center_institution_id or target == center_institution_id:
            edge_color = "#3498db"
        else:
            edge_color = "#cccccc"

        net.add_edge(
            source,
            target,
            value=weight,
            title=f"转诊次数: {weight}",
            color=edge_color,
            width=edge_width,
        )

    # 设置选项
    net.set_options("""
    {
      "nodes": {
        "borderWidth": 2,
        "font": {"size": 12, "face": "arial"}
      },
      "edges": {
        "color": {"inherit": "both"},
        "arrows": {"to": {"enabled": true, "scaleFactor": 0.4}},
        "smooth": {"enabled": true, "type": "curvedCW"}
      },
      "physics": {
        "forceAtlas2Based": {
          "gravitationalConstant": -30,
          "centralGravity": 0.05,
          "springLength": 100
        },
        "maxVelocity": 30,
        "solver": "forceAtlas2Based"
      }
    }
    """)

    if output_path:
        net.save_graph(output_path)
        return output_path
    else:
        # 返回HTML字符串
        return net.generate_html()