"""Graph statistics for referral network analysis."""

from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

import networkx as nx

from ..data.models import ReferralRecord, Institution


@dataclass
class DegreeDistribution:
    """节点的度分布统计。"""
    in_degrees: Dict[str, int]
    out_degrees: Dict[str, int]
    total_degrees: Dict[str, int]
    avg_in_degree: float
    avg_out_degree: float
    avg_total_degree: float


@dataclass
class TopInstitution:
    """TOP机构信息。"""
    node_id: str
    name: str
    value: int


class ReferralGraphStats:
    """转诊有向图的基本统计方法。"""

    def __init__(self, graph: nx.DiGraph, institutions: Optional[List[Institution]] = None):
        """初始化统计器。

        Args:
            graph: networkx 有向图
            institutions: 机构信息列表（可选，用于获取机构名称）
        """
        self._graph = graph
        self._institutions: Dict[str, Institution] = {}
        if institutions:
            for inst in institutions:
                self._institutions[inst.id] = inst

    def in_degree(self, node_id: Optional[str] = None) -> Dict[str, int] | int:
        """获取入度分布或单个节点的入度。

        Args:
            node_id: 若指定则返回该节点的入度，否则返回所有节点的入度字典

        Returns:
            入度字典或单个入度值
        """
        if node_id is not None:
            return self._graph.in_degree(node_id)
        return dict(self._graph.in_degree())

    def out_degree(self, node_id: Optional[str] = None) -> Dict[str, int] | int:
        """获取出度分布或单个节点的出度。

        Args:
            node_id: 若指定则返回该节点的出度，否则返回所有节点的出度字典

        Returns:
            出度字典或单个出度值
        """
        if node_id is not None:
            return self._graph.out_degree(node_id)
        return dict(self._graph.out_degree())

    def degree_distribution(self) -> DegreeDistribution:
        """返回度分布统计。

        Returns:
            DegreeDistribution 对象
        """
        in_degrees = dict(self._graph.in_degree())
        out_degrees = dict(self._graph.out_degree())

        total_degrees = {}
        for node in self._graph.nodes():
            total_degrees[node] = in_degrees.get(node, 0) + out_degrees.get(node, 0)

        all_in = list(in_degrees.values())
        all_out = list(out_degrees.values())
        all_total = list(total_degrees.values())

        return DegreeDistribution(
            in_degrees=in_degrees,
            out_degrees=out_degrees,
            total_degrees=total_degrees,
            avg_in_degree=sum(all_in) / len(all_in) if all_in else 0.0,
            avg_out_degree=sum(all_out) / len(all_out) if all_out else 0.0,
            avg_total_degree=sum(all_total) / len(all_total) if all_total else 0.0
        )

    def top_sources(self, n: int = 10) -> List[TopInstitution]:
        """返回最多转出的机构。

        Args:
            n: 返回数量

        Returns:
            TopInstitution 列表（按转出次数降序）
        """
        out_degrees = dict(self._graph.out_degree())
        sorted_nodes = sorted(out_degrees.items(), key=lambda x: x[1], reverse=True)

        result = []
        for node_id, degree in sorted_nodes[:n]:
            inst = self._institutions.get(node_id)
            name = inst.name if inst else node_id
            result.append(TopInstitution(node_id=node_id, name=name, value=degree))
        return result

    def top_targets(self, n: int = 10) -> List[TopInstitution]:
        """返回最多转入的机构。

        Args:
            n: 返回数量

        Returns:
            TopInstitution 列表（按转入次数降序）
        """
        in_degrees = dict(self._graph.in_degree())
        sorted_nodes = sorted(in_degrees.items(), key=lambda x: x[1], reverse=True)

        result = []
        for node_id, degree in sorted_nodes[:n]:
            inst = self._institutions.get(node_id)
            name = inst.name if inst else node_id
            result.append(TopInstitution(node_id=node_id, name=name, value=degree))
        return result

    def path_length_stats(self) -> Dict[str, int]:
        """返回所有节点对之间最短路径长度的分布统计。

        Returns:
            dict: {路径长度: 节点对数量}
        """
        path_lengths: Dict[int, int] = {}

        try:
            # 对于连通图，计算所有节点对之间的最短路径
            for node in self._graph.nodes():
                lengths = nx.single_source_shortest_path_length(self._graph, node)
                for target, length in lengths.items():
                    if node != target:  # 排除自身到自身
                        # 每个路径只统计一次（从源节点出发）
                        pass

            # 使用 Floyd-Warshall 或对每个源节点计算最短路径
            # 为避免 O(n^3) 复杂度，对大图采用采样
            nodes = list(self._graph.nodes())
            node_count = len(nodes)

            if node_count <= 50:
                # 小图：计算所有节点对
                for i, source in enumerate(nodes):
                    for target in nodes[i+1:]:
                        try:
                            length = nx.shortest_path_length(self._graph, source, target)
                            path_lengths[length] = path_lengths.get(length, 0) + 1
                        except nx.NetworkXNoPath:
                            pass
            else:
                # 大图：只统计可达节点对
                for source in nodes:
                    try:
                        lengths = nx.single_source_shortest_path_length(self._graph, source)
                        for target, length in lengths.items():
                            if source != target:
                                path_lengths[length] = path_lengths.get(length, 0) + 1
                    except Exception:
                        pass

        except Exception:
            pass

        return path_lengths

    def pagerank(self, alpha: float = 0.85, iterations: int = 100) -> Dict[str, float]:
        """计算 PageRank 值。

        Args:
            alpha: 阻尼系数
            iterations: 迭代次数

        Returns:
            dict: {节点ID: PageRank值}
        """
        return nx.pagerank(self._graph, alpha=alpha, max_iter=iterations)

    def top_pagerank(self, n: int = 10) -> List[TopInstitution]:
        """返回 PageRank 最高的机构。

        Args:
            n: 返回数量

        Returns:
            TopInstitution 列表（按 PageRank 值降序）
        """
        pr_scores = self.pagerank()
        sorted_nodes = sorted(pr_scores.items(), key=lambda x: x[1], reverse=True)

        result = []
        for node_id, score in sorted_nodes[:n]:
            inst = self._institutions.get(node_id)
            name = inst.name if inst else node_id
            result.append(TopInstitution(node_id=node_id, name=name, value=int(score * 1000)))
        return result

    def density(self) -> float:
        """计算图的密度。"""
        return nx.density(self._graph)

    def weakly_connected_components(self) -> int:
        """返回弱连通分量数量。"""
        return nx.number_weakly_connected_components(self._graph)

    def __str__(self) -> str:
        """返回可读统计摘要。"""
        if self._graph is None:
            return "ReferralGraphStats(empty)"

        node_count = self._graph.number_of_nodes()
        edge_count = self._graph.number_of_edges()
        dist = self.degree_distribution()

        lines = [
            f"=== 医联体转诊网络统计摘要 ===",
            f"节点数（机构）: {node_count}",
            f"边数（转诊关系）: {edge_count}",
            f"网络密度: {self.density():.4f}",
            f"弱连通分量数: {self.weakly_connected_components()}",
            f"平均入度: {dist.avg_in_degree:.2f}",
            f"平均出度: {dist.avg_out_degree:.2f}",
            f"平均度: {dist.avg_total_degree:.2f}",
            f"平均最短路径长度: {self._avg_shortest_path():.2f}" if self._graph.number_of_nodes() > 1 else "平均最短路径长度: N/A",
        ]
        return "\n".join(lines)

    def _avg_shortest_path(self) -> float:
        """计算平均最短路径长度。"""
        if self._graph.number_of_nodes() <= 1:
            return 0.0

        total_length = 0
        count = 0
        nodes = list(self._graph.nodes())

        for i, source in enumerate(nodes):
            for target in nodes[i+1:]:
                try:
                    length = nx.shortest_path_length(self._graph, source, target)
                    total_length += length
                    count += 1
                except nx.NetworkXNoPath:
                    pass

        return total_length / count if count > 0 else float('inf')