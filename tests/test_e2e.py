"""End-to-end integration tests for the referral anomaly detector."""
import os
import json
import tempfile
import shutil
from pathlib import Path

import pytest

# Ensure project is importable
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.importer import ReferralDataset
from src.data.normalizer import InstitutionNormalizer, NormalizationConfig
from src.engine.graph_builder import ReferralGraphBuilder
from src.engine.graph_stats import ReferralGraphStats


class TestEndToEnd:
    """End-to-end integration tests."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Set up test fixtures."""
        self.data_dir = Path(__file__).parent.parent / "data"
        self.temp_dir = tempfile.mkdtemp()
        self.temp_data_dir = Path(self.temp_dir) / "data"
        self.temp_data_dir.mkdir()

        # Copy sample data to temp dir
        shutil.copy(self.data_dir / "institutions.csv", self.temp_data_dir / "institutions.csv")
        shutil.copy(self.data_dir / "referrals.csv", self.temp_data_dir / "referrals.csv")

        self.output_dir = Path(self.temp_dir) / "output"
        self.output_dir.mkdir()

        yield

        # Cleanup
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_data_loading(self):
        """Test data import and normalization pipeline."""
        dataset = ReferralDataset()

        # Import data
        institutions = dataset.load_institutions(str(self.temp_data_dir / "institutions.csv"))
        referrals = dataset.load_referrals(str(self.temp_data_dir / "referrals.csv"))

        assert len(institutions) == 30, "Should load 30 institutions"
        assert len(referrals) == 5000, "Should load 5000 referral records"

        # Normalize
        norm_config = NormalizationConfig()
        normalizer = InstitutionNormalizer(norm_config)
        normalizer.build_mapping(institutions)
        normalized_refs = normalizer.normalize_records(referrals)

        assert len(normalized_refs) == 5000

        # Build graph
        graph_builder = ReferralGraphBuilder()
        graph = graph_builder.build_graph(normalized_refs)

        assert graph.number_of_nodes() == 30, "Graph should have 30 nodes"
        assert graph.number_of_edges() > 0, "Graph should have edges"

    def test_graph_statistics(self):
        """Test graph statistics calculation."""
        dataset = ReferralDataset()
        institutions = dataset.load_institutions(str(self.temp_data_dir / "institutions.csv"))
        referrals = dataset.load_referrals(str(self.temp_data_dir / "referrals.csv"))

        norm_config = NormalizationConfig()
        normalizer = InstitutionNormalizer(norm_config)
        normalizer.build_mapping(institutions)
        normalized_refs = normalizer.normalize_records(referrals)

        graph_builder = ReferralGraphBuilder()
        graph = graph_builder.build_graph(normalized_refs)

        # Test graph stats module
        stats = ReferralGraphStats(graph)
        degree_dist = stats.degree_distribution()
        assert len(degree_dist.in_degrees) > 0

        top_sources = stats.top_sources(5)
        assert len(top_sources) <= 5

        top_targets = stats.top_targets(5)
        assert len(top_targets) <= 5

        # Test pagerank
        pagerank = stats.pagerank()
        assert len(pagerank) == 30

        # Test density
        density = stats.density()
        assert 0 <= density <= 1

    def test_json_import_export_pipeline(self):
        """Test JSON import/export via CLI-style functions."""
        dataset = ReferralDataset()
        institutions = dataset.load_institutions(str(self.temp_data_dir / "institutions.csv"))
        referrals = dataset.load_referrals(str(self.temp_data_dir / "referrals.csv"))

        # Normalize
        norm_config = NormalizationConfig()
        normalizer = InstitutionNormalizer(norm_config)
        normalizer.build_mapping(institutions)
        normalized_refs = normalizer.normalize_records(referrals)

        # Export to JSON
        inst_output = self.temp_data_dir / "normalized_institutions.json"
        ref_output = self.temp_data_dir / "normalized_referrals.json"

        inst_data = [inst.to_dict() for inst in institutions]
        with open(inst_output, "w", encoding="utf-8") as f:
            json.dump(inst_data, f, ensure_ascii=False, indent=2)

        ref_data = [rec.to_dict() for rec in normalized_refs]
        with open(ref_output, "w", encoding="utf-8") as f:
            json.dump(ref_data, f, ensure_ascii=False, indent=2)

        # Verify files exist and are valid JSON
        assert inst_output.exists()
        assert ref_output.exists()

        with open(inst_output, "r", encoding="utf-8") as f:
            loaded_inst = json.load(f)
        assert len(loaded_inst) == 30

        with open(ref_output, "r", encoding="utf-8") as f:
            loaded_ref = json.load(f)
        assert len(loaded_ref) == 5000

    def test_bypass_detector_isolation(self):
        """Test bypass detector in isolation (fast test)."""
        dataset = ReferralDataset()
        institutions = dataset.load_institutions(str(self.temp_data_dir / "institutions.csv"))
        referrals = dataset.load_referrals(str(self.temp_data_dir / "referrals.csv"))

        norm_config = NormalizationConfig()
        normalizer = InstitutionNormalizer(norm_config)
        normalizer.build_mapping(institutions)
        normalized_refs = normalizer.normalize_records(referrals)

        graph_builder = ReferralGraphBuilder()
        graph = graph_builder.build_graph(normalized_refs)

        # Test bypass detector in isolation
        from src.engine.detectors.bypass_detector import BypassDetector
        bypass = BypassDetector()
        result = bypass.detect(graph, normalized_refs, institutions)
        assert isinstance(result, list)

    def test_blockage_detector_isolation(self):
        """Test blockage detector in isolation (fast test)."""
        dataset = ReferralDataset()
        institutions = dataset.load_institutions(str(self.temp_data_dir / "institutions.csv"))
        referrals = dataset.load_referrals(str(self.temp_data_dir / "referrals.csv"))

        norm_config = NormalizationConfig()
        normalizer = InstitutionNormalizer(norm_config)
        normalizer.build_mapping(institutions)
        normalized_refs = normalizer.normalize_records(referrals)

        graph_builder = ReferralGraphBuilder()
        graph = graph_builder.build_graph(normalized_refs)

        # Test blockage detector in isolation
        from src.engine.detectors.blockage_detector import BlockageDetector
        blockage = BlockageDetector()
        result = blockage.detect(graph, normalized_refs, institutions)
        assert isinstance(result, list)