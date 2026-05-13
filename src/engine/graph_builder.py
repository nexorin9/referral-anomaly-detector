"""Build referral directed graph using networkx."""

import networkx as nx
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass

from ..data.models import ReferralRecord, Institution


@dataclass
class EdgeInfo:
    """边上相关信息。"""
    source: str
    target: str
    weight: int
    records: List[ReferralRecord]

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "target": self.target,
            "weight": self.weight,
            "record_count": len(self.records)
        }


@dataclass
class NodeInfo:
    """节点相关信息。"""
    node_id: str
    name: str
    level: str
    in_degree: int
    out_degree: int
    total_degree: int

    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "name": self.name,
            "level": self.level,
            "in_degree": self.in_degree,
            "out_degree": self.out_degree,
            "total_degree": self.total_degree
        }


class ReferralGraphBuilder:
    """构建医联体转诊有向图。

    用 networkx.DiGraph 构建有向图，节点=机构，边=转诊关系，权重=转诊次数。
    """

    def __init__(self):
        self._graph: Optional[nx.DiGraph] = None
        self._institutions: Dict[str, Institution] = {}
        self._edge_records: Dict[Tuple[str, str], List[ReferralRecord]] = {}

    def build_graph(
        self,
        records: List[ReferralRecord],
        institutions: Optional[List[Institution]] = None
    ) -> nx.DiGraph:
        """从转诊记录构建有向图。

        Args:
            records: 转诊记录列表
            institutions: 机构信息列表（可选，用于节点属性）

        Returns:
            networkx.DiGraph 对象
        """
        # 建立机构ID到Institution的映射
        self._institutions = {}
        if institutions:
            for inst in institutions:
                self._institutions[inst.id] = inst

        # 创建有向图
        self._graph = nx.DiGraph()

        # 添加节点
        for record in records:
            if record.source_id not in self._graph:
                self._graph.add_node(
                    record.source_id,
                    institution_id=record.source_id,
                    name=self._institutions.get(record.source_id, type('obj', (object,), {'name': record.source_id})()).name,
                    level=self._institutions.get(record.source_id, type('obj', (object,), {'level': 'unknown'})()).level
                )
            if record.target_id not in self._graph:
                self._graph.add_node(
                    record.target_id,
                    institution_id=record.target_id,
                    name=self._institutions.get(record.target_id, type('obj', (object,), {'name': record.target_id})()).name,
                    level=self._institutions.get(record.target_id, type('obj', (object,), {'level': 'unknown'})()).level
                )

        # 统计每条边的权重和记录（排除自环）
        self._edge_records = {}
        for record in records:
            # 排除自环
            if record.source_id == record.target_id:
                continue
            edge = (record.source_id, record.target_id)
            if edge not in self._edge_records:
                self._edge_records[edge] = []
            self._edge_records[edge].append(record)

        # 添加边（权重=转诊次数）
        for (source, target), recs in self._edge_records.items():
            self._graph.add_edge(
                source,
                target,
                weight=len(recs),
                records=[r.to_dict() for r in recs]
            )

        return self._graph

    def get_node_info(self, node_id: str) -> Optional[NodeInfo]:
        """获取节点信息。

        Args:
            node_id: 机构ID

        Returns:
            NodeInfo对象，若节点不存在返回None
        """
        if self._graph is None or node_id not in self._graph:
            return None

        in_deg = self._graph.in_degree(node_id)
        out_deg = self._graph.out_degree(node_id)

        node_data = self._graph.nodes[node_id]
        inst = self._institutions.get(node_id)

        return NodeInfo(
            node_id=node_id,
            name=node_data.get('name', node_id),
            level=node_data.get('level', inst.level if inst else 'unknown'),
            in_degree=in_deg,
            out_degree=out_deg,
            total_degree=in_deg + out_deg
        )

    def get_edge_info(self, source: str, target: str) -> Optional[EdgeInfo]:
        """获取边上信息。

        Args:
            source: 转出机构ID
            target: 转入机构ID

        Returns:
            EdgeInfo对象，若边不存在返回None
        """
        if self._graph is None or not self._graph.has_edge(source, target):
            return None

        edge_data = self._graph.edges[source, target]
        records = self._edge_records.get((source, target), [])

        return EdgeInfo(
            source=source,
            target=target,
            weight=edge_data.get('weight', 0),
            records=records
        )

    def to_adjacency_list(self) -> Dict[str, List[Tuple[str, int]]]:
        """导出邻接表。

        Returns:
            dict: {机构ID: [(邻居ID, 权重), ...]}
        """
        if self._graph is None:
            return {}

        adj = {}
        for node in self._graph.nodes():
            neighbors = []
            for successor in self._graph.successors(node):
                weight = self._graph.edges[node, successor].get('weight', 1)
                neighbors.append((successor, weight))
            adj[node] = neighbors

        return adj

    def get_graph(self) -> Optional[nx.DiGraph]:
        """获取构建好的图对象。"""
        return self._graph

    def get_edge_weights(self) -> Dict[Tuple[str, str], int]:
        """获取所有边的权重（转诊次数）。

        Returns:
            dict: {(source, target): weight}
        """
        if self._graph is None:
            return {}
        return {
            (u, v): self._graph.edges[u, v].get('weight', 1)
            for u, v in self._graph.edges()
        }

    def __repr__(self) -> str:
        if self._graph is None:
            return "ReferralGraphBuilder(empty)"
        return (
            f"ReferralGraphBuilder(nodes={self._graph.number_of_nodes()}, "
            f"edges={self._graph.number_of_edges()})"
        )