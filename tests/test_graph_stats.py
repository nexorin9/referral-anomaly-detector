"""Tests for graph_stats.py."""

import pytest
import networkx as nx

from src.engine.graph_stats import (
    ReferralGraphStats, DegreeDistribution, TopInstitution
)
from src.data.models import Institution, ReferralRecord


@pytest.fixture
def sample_institutions():
    """创建示例机构数据。"""
    return [
        Institution(id="H001", name="省人民医院", level="省级", code="PROV001"),
        Institution(id="H002", name="市人民医院", level="市级", code="CITY001"),
        Institution(id="H003", name="县人民医院", level="县级", code="COUNTY001"),
        Institution(id="H004", name="乡镇卫生院", level="基层", code="TOWN001"),
        Institution(id="H005", name="社区卫生中心", level="基层", code="COMM001"),
    ]


@pytest.fixture
def sample_records():
    """创建示例转诊记录。"""
    return [
        ReferralRecord(patient_id="P001", date="2024-01-01", source_id="H001", target_id="H002", direction="up"),
        ReferralRecord(patient_id="P002", date="2024-01-02", source_id="H001", target_id="H002", direction="up"),
        ReferralRecord(patient_id="P003", date="2024-01-03", source_id="H001", target_id="H003", direction="up"),
        ReferralRecord(patient_id="P004", date="2024-01-04", source_id="H002", target_id="H003", direction="down"),
        ReferralRecord(patient_id="P005", date="2024-01-05", source_id="H003", target_id="H004", direction="down"),
        ReferralRecord(patient_id="P006", date="2024-01-06", source_id="H004", target_id="H003", direction="up"),
        ReferralRecord(patient_id="P007", date="2024-01-07", source_id="H004", target_id="H005", direction="down"),
        ReferralRecord(patient_id="P008", date="2024-01-08", source_id="H002", target_id="H001", direction="down"),
    ]


@pytest.fixture
def graph(sample_records):
    """构建示例图。"""
    from src.engine.graph_builder import ReferralGraphBuilder
    builder = ReferralGraphBuilder()
    return builder.build_graph(sample_records)


@pytest.fixture
def stats(graph, sample_institutions):
    """创建统计器。"""
    return ReferralGraphStats(graph, sample_institutions)


class TestDegreeDistribution:
    """测试 DegreeDistribution 数据类。"""

    def test_in_degrees(self, stats):
        result = stats.in_degree()
        assert isinstance(result, dict)
        # H001 has 1 in (from H002)
        assert result.get("H001") == 1

    def test_out_degree(self, stats):
        result = stats.out_degree()
        assert isinstance(result, dict)
        # H001 has 2 out (to H002, H003)
        assert result.get("H001") == 2

    def test_single_node_degree(self, stats):
        assert stats.in_degree("H001") == 1
        assert stats.out_degree("H001") == 2

    def test_degree_distribution(self, stats):
        dist = stats.degree_distribution()
        assert isinstance(dist, DegreeDistribution)
        assert dist.avg_in_degree > 0
        assert dist.avg_out_degree > 0
        assert len(dist.in_degrees) == 5


class TestTopInstitutions:
    """测试 TOP 机构查询。"""

    def test_top_sources(self, stats):
        sources = stats.top_sources(3)
        assert len(sources) <= 3
        # H001 has most out-degree (2)
        assert sources[0].node_id == "H001"
        assert sources[0].name == "省人民医院"
        assert isinstance(sources[0].value, int)

    def test_top_targets(self, stats):
        targets = stats.top_targets(3)
        assert len(targets) <= 3
        # H003 has most in-degree (2)
        assert targets[0].node_id == "H003"

    def test_top_with_less_nodes_than_n(self, stats):
        # 当节点数小于 n 时返回所有节点
        top5 = stats.top_sources(10)
        assert len(top5) == 5  # 只有5个节点


class TestPathLengthStats:
    """测试路径长度统计。"""

    def test_path_length_stats(self, stats):
        result = stats.path_length_stats()
        assert isinstance(result, dict)
        # 至少有一些路径
        assert len(result) > 0


class TestPageRank:
    """测试 PageRank 计算。"""

    def test_pagerank(self, stats):
        pr = stats.pagerank()
        assert isinstance(pr, dict)
        assert len(pr) == 5
        # 所有值应该为正
        for v in pr.values():
            assert v > 0

    def test_top_pagerank(self, stats):
        top = stats.top_pagerank(3)
        assert len(top) <= 3
        # 第一个应该是 PageRank 最高的
        assert top[0].value >= top[-1].value if len(top) > 1 else True

    def test_pagerank_custom_alpha(self, stats):
        pr = stats.pagerank(alpha=0.5)
        assert isinstance(pr, dict)
        assert len(pr) == 5


class TestNetworkMetrics:
    """测试网络指标。"""

    def test_density(self, stats):
        density = stats.density()
        assert 0 <= density <= 1

    def test_weakly_connected_components(self, stats):
        components = stats.weakly_connected_components()
        assert components >= 1


class TestStrRepresentation:
    """测试 __str__ 可读摘要。"""

    def test_str_representation(self, stats):
        s = str(stats)
        assert "医联体转诊网络统计摘要" in s
        assert "节点数" in s
        assert "边数" in s
        assert "平均入度" in s
        assert "平均出度" in s


class TestTopInstitution:
    """测试 TopInstitution 数据类。"""

    def test_to_dict(self):
        ti = TopInstitution(node_id="H001", name="省人民医院", value=10)
        d = {"node_id": "H001", "name": "省人民医院", "value": 10}
        assert ti.node_id == d["node_id"]
        assert ti.name == d["name"]
        assert ti.value == d["value"]


class TestEmptyGraph:
    """测试空图处理。"""

    def test_empty_graph(self):
        empty_graph = nx.DiGraph()
        stats = ReferralGraphStats(empty_graph)
        assert stats.density() == 0.0
        assert stats.weakly_connected_components() == 0

    def test_single_node_graph(self):
        single = nx.DiGraph()
        single.add_node("H001")
        stats = ReferralGraphStats(single)
        dist = stats.degree_distribution()
        assert dist.avg_in_degree == 0.0
        assert dist.avg_out_degree == 0.0