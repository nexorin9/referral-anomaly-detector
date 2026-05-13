"""Tests for graph_builder module."""

import pytest
from datetime import datetime
from src.engine.graph_builder import ReferralGraphBuilder, NodeInfo, EdgeInfo
from src.data.models import ReferralRecord, Institution


class TestReferralGraphBuilder:
    """Test ReferralGraphBuilder class."""

    def test_build_graph_empty(self):
        """Test building graph with empty records."""
        builder = ReferralGraphBuilder()
        graph = builder.build_graph([])
        assert graph.number_of_nodes() == 0
        assert graph.number_of_edges() == 0

    def test_build_graph_basic(self):
        """Test basic graph building."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
            ReferralRecord("P2", "2024-01-02", "A", "B", "up"),
            ReferralRecord("P3", "2024-01-03", "B", "C", "down"),
        ]
        builder = ReferralGraphBuilder()
        graph = builder.build_graph(records)

        assert graph.number_of_nodes() == 3
        assert graph.number_of_edges() == 2
        assert graph.has_edge("A", "B")
        assert graph.has_edge("B", "C")
        assert graph.edges["A", "B"]["weight"] == 2
        assert graph.edges["B", "C"]["weight"] == 1

    def test_build_graph_with_institutions(self):
        """Test graph building with institution info."""
        institutions = [
            Institution("A", "省医院", "province", "PROV001"),
            Institution("B", "市医院", "city", "CITY001"),
            Institution("C", "县医院", "county", "CTY001"),
        ]
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
        ]
        builder = ReferralGraphBuilder()
        graph = builder.build_graph(records, institutions)

        # 节点从转诊记录中添加，机构信息仅提供节点属性
        assert graph.number_of_nodes() == 2  # 只有A和B出现在records中
        assert graph.nodes["A"]["name"] == "省医院"
        assert graph.nodes["A"]["level"] == "province"
        assert graph.nodes["B"]["name"] == "市医院"
        assert graph.nodes["B"]["level"] == "city"

    def test_build_graph_duplicate_records(self):
        """Test that duplicate records increment weight."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
            ReferralRecord("P2", "2024-01-02", "A", "B", "up"),
            ReferralRecord("P3", "2024-01-03", "A", "B", "up"),
        ]
        builder = ReferralGraphBuilder()
        graph = builder.build_graph(records)

        assert graph.has_edge("A", "B")
        assert graph.edges["A", "B"]["weight"] == 3

    def test_get_node_info(self):
        """Test get_node_info method."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
            ReferralRecord("P2", "2024-01-02", "A", "B", "up"),
            ReferralRecord("P3", "2024-01-03", "B", "C", "down"),
        ]
        institutions = [
            Institution("A", "省医院", "province", "PROV001"),
            Institution("B", "市医院", "city", "CITY001"),
            Institution("C", "县医院", "county", "CTY001"),
        ]
        builder = ReferralGraphBuilder()
        builder.build_graph(records, institutions)

        node_a = builder.get_node_info("A")
        assert node_a is not None
        assert node_a.node_id == "A"
        assert node_a.name == "省医院"
        assert node_a.level == "province"
        assert node_a.in_degree == 0
        assert node_a.out_degree == 1

        node_b = builder.get_node_info("B")
        assert node_b is not None
        assert node_b.in_degree == 1
        assert node_b.out_degree == 1
        assert node_b.total_degree == 2

    def test_get_node_info_not_exists(self):
        """Test get_node_info with non-existent node."""
        builder = ReferralGraphBuilder()
        builder.build_graph([])
        assert builder.get_node_info("NOTEXIST") is None

    def test_get_edge_info(self):
        """Test get_edge_info method."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
            ReferralRecord("P2", "2024-01-02", "A", "B", "up"),
        ]
        builder = ReferralGraphBuilder()
        builder.build_graph(records)

        edge = builder.get_edge_info("A", "B")
        assert edge is not None
        assert edge.source == "A"
        assert edge.target == "B"
        assert edge.weight == 2
        assert len(edge.records) == 2

    def test_get_edge_info_not_exists(self):
        """Test get_edge_info with non-existent edge."""
        builder = ReferralGraphBuilder()
        builder.build_graph([])
        assert builder.get_edge_info("A", "B") is None

    def test_to_adjacency_list(self):
        """Test adjacency list export."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
            ReferralRecord("P2", "2024-01-02", "A", "C", "up"),
            ReferralRecord("P3", "2024-01-03", "B", "C", "down"),
        ]
        builder = ReferralGraphBuilder()
        builder.build_graph(records)

        adj = builder.to_adjacency_list()
        assert "A" in adj
        assert ("B", 1) in adj["A"]
        assert ("C", 1) in adj["A"]
        assert ("C", 1) in adj["B"]
        assert "B" not in adj["C"]

    def test_get_edge_weights(self):
        """Test get_edge_weights method."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "B", "up"),
            ReferralRecord("P2", "2024-01-02", "A", "B", "up"),
            ReferralRecord("P3", "2024-01-03", "B", "C", "down"),
        ]
        builder = ReferralGraphBuilder()
        builder.build_graph(records)

        weights = builder.get_edge_weights()
        assert weights[("A", "B")] == 2
        assert weights[("B", "C")] == 1
        assert ("A", "C") not in weights

    def test_self_loop_excluded(self):
        """Test that self-loop records are excluded."""
        records = [
            ReferralRecord("P1", "2024-01-01", "A", "A", "up"),
        ]
        builder = ReferralGraphBuilder()
        graph = builder.build_graph(records)
        # Self-loop should not create an edge
        assert graph.number_of_edges() == 0

    def test_node_info_to_dict(self):
        """Test NodeInfo to_dict method."""
        info = NodeInfo("A", "省医院", "province", 2, 3, 5)
        d = info.to_dict()
        assert d["node_id"] == "A"
        assert d["name"] == "省医院"
        assert d["level"] == "province"
        assert d["in_degree"] == 2
        assert d["out_degree"] == 3
        assert d["total_degree"] == 5

    def test_edge_info_to_dict(self):
        """Test EdgeInfo to_dict method."""
        records = [ReferralRecord("P1", "2024-01-01", "A", "B", "up")]
        info = EdgeInfo("A", "B", 5, records)
        d = info.to_dict()
        assert d["source"] == "A"
        assert d["target"] == "B"
        assert d["weight"] == 5
        assert d["record_count"] == 1

    def test_repr(self):
        """Test __repr__ method."""
        builder = ReferralGraphBuilder()
        assert repr(builder) == "ReferralGraphBuilder(empty)"

        records = [ReferralRecord("P1", "2024-01-01", "A", "B", "up")]
        builder.build_graph(records)
        assert "ReferralGraphBuilder" in repr(builder)
        assert "nodes=2" in repr(builder)
        assert "edges=1" in repr(builder)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])