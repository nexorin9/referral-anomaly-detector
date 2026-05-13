"""Tests for visualize modules."""

import tempfile
from pathlib import Path

import networkx as nx
import pytest

from src.data.models import Institution
from src.engine.anomaly_engine import AnomalyResult
from src.visualize.graph_html import generate_graph_html, generate_subgraph_html


# Sample test data
SAMPLE_INSTITUTIONS = [
    Institution(id="I001", name="省人民医院", level="province", code="PROV001"),
    Institution(id="I002", name="市第一医院", level="city", code="CITY001"),
    Institution(id="I003", name="县人民医院", level="county", code="CTY001"),
    Institution(id="I004", name="乡镇卫生院", level="township", code="TOWN001"),
]


def create_sample_graph():
    """Create a sample referral graph."""
    G = nx.DiGraph()
    G.add_node("I001", level="province", name="省人民医院")
    G.add_node("I002", level="city", name="市第一医院")
    G.add_node("I003", level="county", name="县人民医院")
    G.add_node("I004", level="township", name="乡镇卫生院")
    G.add_edge("I001", "I002", weight=5)
    G.add_edge("I001", "I003", weight=3)
    G.add_edge("I002", "I001", weight=2)
    G.add_edge("I002", "I003", weight=4)
    G.add_edge("I003", "I004", weight=6)
    G.add_edge("I004", "I003", weight=1)
    return G


class TestGenerateGraphHtml:
    """Tests for generate_graph_html function."""

    def test_generate_graph_html_basic(self, tmp_path):
        """Test basic graph HTML generation."""
        graph = create_sample_graph()
        output_file = tmp_path / "graph.html"

        generate_graph_html(
            graph=graph,
            institutions=SAMPLE_INSTITUTIONS,
            output_path=str(output_file),
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        # pyvis generates HTML with vis.js structure
        assert "<html>" in content
        assert "vis.network" in content or "vis.js" in content

    def test_generate_graph_html_with_anomaly_results(self, tmp_path):
        """Test graph HTML generation with anomaly results."""
        graph = create_sample_graph()
        output_file = tmp_path / "graph.html"

        anomalies = [
            AnomalyResult(
                anomaly_type="bypass",
                institution_id="I001",
                institution_name="省人民医院",
                patient_id="P001",
                description="Test bypass",
                severity="high",
            )
        ]

        generate_graph_html(
            graph=graph,
            institutions=SAMPLE_INSTITUTIONS,
            output_path=str(output_file),
            anomaly_results=anomalies,
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "<html>" in content

    def test_generate_graph_html_with_highlight(self, tmp_path):
        """Test graph HTML generation with institution highlight."""
        graph = create_sample_graph()
        output_file = tmp_path / "graph.html"

        generate_graph_html(
            graph=graph,
            institutions=SAMPLE_INSTITUTIONS,
            output_path=str(output_file),
            highlight_institution="I001",
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "<html>" in content

    def test_generate_graph_html_with_edge_weights(self, tmp_path):
        """Test graph HTML generation with edge weights."""
        graph = nx.DiGraph()
        graph.add_node("A")
        graph.add_node("B")
        graph.add_edge("A", "B", weight=10)
        output_file = tmp_path / "graph.html"

        generate_graph_html(
            graph=graph,
            institutions=[],
            output_path=str(output_file),
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "<html>" in content

    def test_generate_graph_html_with_edge_weights(self, tmp_path):
        """Test graph HTML generation with edge weights."""
        graph = nx.DiGraph()
        graph.add_node("A")
        graph.add_node("B")
        graph.add_edge("A", "B", weight=10)
        output_file = tmp_path / "graph.html"

        generate_graph_html(
            graph=graph,
            institutions=[],
            output_path=str(output_file),
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "<html>" in content


class TestGenerateSubgraphHtml:
    """Tests for generate_subgraph_html function."""

    def test_generate_subgraph_html_basic(self, tmp_path):
        """Test basic subgraph HTML generation."""
        graph = create_sample_graph()
        output_file = tmp_path / "subgraph.html"

        result = generate_subgraph_html(
            graph=graph,
            center_institution_id="I001",
            institutions=SAMPLE_INSTITUTIONS,
            depth=1,
            output_path=str(output_file),
        )

        assert output_file.exists()
        assert result == str(output_file)

    def test_generate_subgraph_html_no_output_path(self, tmp_path):
        """Test subgraph HTML generation without output path (returns HTML string)."""
        graph = create_sample_graph()

        result = generate_subgraph_html(
            graph=graph,
            center_institution_id="I001",
            institutions=SAMPLE_INSTITUTIONS,
            depth=1,
        )

        assert isinstance(result, str)
        assert len(result) > 0
        assert "<html>" in result

    def test_generate_subgraph_html_depth_2(self, tmp_path):
        """Test subgraph HTML generation with depth 2."""
        graph = create_sample_graph()
        output_file = tmp_path / "subgraph.html"

        result = generate_subgraph_html(
            graph=graph,
            center_institution_id="I001",
            institutions=SAMPLE_INSTITUTIONS,
            depth=2,
            output_path=str(output_file),
        )

        assert output_file.exists()

    def test_generate_subgraph_html_single_node(self, tmp_path):
        """Test subgraph with single node graph."""
        graph = nx.DiGraph()
        graph.add_node("I001", level="province", name="省人民医院")
        output_file = tmp_path / "subgraph.html"

        result = generate_subgraph_html(
            graph=graph,
            center_institution_id="I001",
            institutions=[SAMPLE_INSTITUTIONS[0]],
            depth=1,
            output_path=str(output_file),
        )

        assert output_file.exists()

    def test_generate_subgraph_html_institution_not_institutions_list(self, tmp_path):
        """Test subgraph when institution exists in graph but not in institutions list."""
        graph = create_sample_graph()
        output_file = tmp_path / "subgraph.html"

        # Institution I001 is in graph but not in the empty institutions list
        result = generate_subgraph_html(
            graph=graph,
            center_institution_id="I001",
            institutions=[],  # Empty list, I001 not found
            depth=1,
            output_path=str(output_file),
        )

        assert output_file.exists()
