"""Integration tests for CLI commands."""

import json
import os
import tempfile
import shutil
from pathlib import Path

import networkx as nx
import pytest
from click.testing import CliRunner

from src.cli.main import cli
from src.data.models import Institution, ReferralRecord


# Sample test data
SAMPLE_INSTITUTIONS = [
    {"id": "I001", "name": "省人民医院", "level": "province", "code": "PROV001"},
    {"id": "I002", "name": "市第一医院", "level": "city", "code": "CITY001"},
    {"id": "I003", "name": "县人民医院", "level": "county", "code": "CTY001"},
    {"id": "I004", "name": "乡镇卫生院", "level": "township", "code": "TOWN001"},
]

SAMPLE_REFERRALS = [
    {"patient_id": "P001", "date": "2024-01-01", "source_id": "I001", "target_id": "I002", "direction": "down"},
    {"patient_id": "P002", "date": "2024-01-02", "source_id": "I001", "target_id": "I003", "direction": "down"},
    {"patient_id": "P003", "date": "2024-01-03", "source_id": "I002", "target_id": "I001", "direction": "up"},
    {"patient_id": "P004", "date": "2024-01-04", "source_id": "I002", "target_id": "I003", "direction": "down"},
    {"patient_id": "P005", "date": "2024-01-05", "source_id": "I003", "target_id": "I004", "direction": "down"},
    # Bypass anomaly: I001 (province) -> I004 (township), skipping intermediate levels
    {"patient_id": "P006", "date": "2024-01-06", "source_id": "I001", "target_id": "I004", "direction": "down"},
    # Ping-pong: P007 bounces between I002 and I003
    {"patient_id": "P007", "date": "2024-01-07", "source_id": "I002", "target_id": "I003", "direction": "down"},
    {"patient_id": "P007", "date": "2024-01-08", "source_id": "I003", "target_id": "I002", "direction": "up"},
    {"patient_id": "P007", "date": "2024-01-09", "source_id": "I002", "target_id": "I003", "direction": "down"},
    {"patient_id": "P007", "date": "2024-01-10", "source_id": "I003", "target_id": "I002", "direction": "up"},
    # Blockage: I001 has many referrals in but none going out
    {"patient_id": "P008", "date": "2024-01-11", "source_id": "I002", "target_id": "I001", "direction": "up"},
    {"patient_id": "P009", "date": "2024-01-12", "source_id": "I003", "target_id": "I001", "direction": "up"},
]


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test data and outputs."""
    temp_path = tempfile.mkdtemp()
    yield temp_path
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def sample_csv_files(temp_dir):
    """Create sample CSV files for testing."""
    import csv

    inst_file = Path(temp_dir) / "institutions.csv"
    ref_file = Path(temp_dir) / "referrals.csv"

    # Write institutions CSV
    with open(inst_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "name", "level", "code"])
        writer.writeheader()
        writer.writerows(SAMPLE_INSTITUTIONS)

    # Write referrals CSV
    with open(ref_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["patient_id", "date", "source_id", "target_id", "direction"])
        writer.writeheader()
        writer.writerows(SAMPLE_REFERRALS)

    return {"institutions": str(inst_file), "referrals": str(ref_file)}


class TestImportCommand:
    """Tests for the import command."""

    def test_import_success(self, temp_dir, sample_csv_files):
        """Test successful data import."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        result = runner.invoke(cli, [
            "import",
            "--institutions", sample_csv_files["institutions"],
            "--referrals", sample_csv_files["referrals"],
            "--output-dir", str(data_dir)
        ])

        assert result.exit_code == 0, f"Import command failed: {result.output}"
        assert (data_dir / "normalized_institutions.json").exists()
        assert (data_dir / "normalized_referrals.json").exists()

        # Verify content
        with open(data_dir / "normalized_institutions.json", "r", encoding="utf-8") as f:
            inst_data = json.load(f)
        assert len(inst_data) == 4

        with open(data_dir / "normalized_referrals.json", "r", encoding="utf-8") as f:
            ref_data = json.load(f)
        assert len(ref_data) == 12

    def test_import_missing_file(self, temp_dir):
        """Test import with missing file."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        result = runner.invoke(cli, [
            "import",
            "--institutions", "nonexistent.csv",
            "--referrals", "also_nonexistent.csv",
            "--output-dir", str(data_dir)
        ])

        assert result.exit_code != 0


class TestBuildGraphCommand:
    """Tests for the build-graph command."""

    def test_build_graph_success(self, temp_dir, sample_csv_files):
        """Test successful graph building."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        # First import data
        runner.invoke(cli, [
            "import",
            "--institutions", sample_csv_files["institutions"],
            "--referrals", sample_csv_files["referrals"],
            "--output-dir", str(data_dir)
        ])

        # Then build graph
        result = runner.invoke(cli, [
            "build-graph",
            "--data-dir", str(data_dir)
        ])

        assert result.exit_code == 0, f"Build-graph command failed: {result.output}"
        assert (data_dir / "referral_graph.gpickle").exists()


class TestDetectCommand:
    """Tests for the detect command."""

    def test_detect_all_types(self, temp_dir, sample_csv_files):
        """Test running all anomaly detectors."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Run detection
        result = runner.invoke(cli, [
            "detect",
            "--data-dir", str(data_dir)
        ])

        assert result.exit_code == 0, f"Detect command failed: {result.output}"
        # Output should contain anomaly statistics
        assert "bypass" in result.output.lower() or "anomaly" in result.output.lower()

    def test_detect_specific_type(self, temp_dir, sample_csv_files):
        """Test running a specific anomaly detector."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Run bypass detection only
        result = runner.invoke(cli, [
            "detect",
            "--data-dir", str(data_dir),
            "--type", "bypass"
        ])

        assert result.exit_code == 0, f"Detect command failed: {result.output}"


class TestAnalyzeInstitutionCommand:
    """Tests for the analyze-institution command."""

    def test_analyze_institution_success(self, temp_dir, sample_csv_files):
        """Test analyzing a specific institution."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Analyze institution
        result = runner.invoke(cli, [
            "analyze-institution",
            "--institution-id", "I001",
            "--data-dir", str(data_dir)
        ])

        assert result.exit_code == 0, f"Analyze-institution command failed: {result.output}"
        assert "省人民医院" in result.output or "I001" in result.output

    def test_analyze_institution_not_found(self, temp_dir, sample_csv_files):
        """Test analyzing a non-existent institution."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Analyze non-existent institution
        result = runner.invoke(cli, [
            "analyze-institution",
            "--institution-id", "NONEXISTENT",
            "--data-dir", str(data_dir)
        ])

        assert result.exit_code != 0


class TestStatsCommand:
    """Tests for the stats command."""

    def test_stats_success(self, temp_dir, sample_csv_files):
        """Test getting network statistics."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        data_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Get stats
        result = runner.invoke(cli, [
            "stats",
            "--data-dir", str(data_dir)
        ])

        assert result.exit_code == 0, f"Stats command failed: {result.output}"
        assert "机构总数" in result.output or "node" in result.output.lower()


class TestReportCommand:
    """Tests for the report command."""

    def test_report_generation(self, temp_dir, sample_csv_files):
        """Test generating HTML reports."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        output_dir = Path(temp_dir) / "output"
        data_dir.mkdir()
        output_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Generate reports
        result = runner.invoke(cli, [
            "report",
            "--data-dir", str(data_dir),
            "--output-dir", str(output_dir)
        ])

        assert result.exit_code == 0, f"Report command failed: {result.output}"
        # Check that report files were created
        assert (output_dir / "graph.html").exists()
        assert (output_dir / "anomaly_report.html").exists()

    def test_report_single_institution(self, temp_dir, sample_csv_files):
        """Test generating a single institution report."""
        runner = CliRunner()
        data_dir = Path(temp_dir) / "data"
        output_dir = Path(temp_dir) / "output"
        data_dir.mkdir()
        output_dir.mkdir()

        # Import and build graph
        runner.invoke(cli, ["import", "--institutions", sample_csv_files["institutions"],
                           "--referrals", sample_csv_files["referrals"], "--output-dir", str(data_dir)])
        runner.invoke(cli, ["build-graph", "--data-dir", str(data_dir)])

        # Generate single institution report
        result = runner.invoke(cli, [
            "report",
            "--data-dir", str(data_dir),
            "--output-dir", str(output_dir),
            "--institution", "I001"
        ])

        assert result.exit_code == 0, f"Report command failed: {result.output}"
        assert (output_dir / "institution_I001.html").exists()
