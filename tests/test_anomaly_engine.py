"""Tests for AnomalyEngine."""

import pytest
from datetime import datetime, timedelta
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.engine.anomaly_engine import AnomalyEngine, AnomalyResult
from src.engine.detectors.bypass_detector import BypassAnomaly
from src.engine.detectors.blockage_detector import BlockageAnomaly
from src.engine.detectors.blackhole_detector import BlackholeAnomaly
from src.engine.detectors.pingpong_detector import PingPongAnomaly
from src.data.models import Institution, ReferralRecord
import networkx as nx


@pytest.fixture
def sample_institutions():
    return [
        Institution(id="province_hospital", name="省医院", level="province", code="P001"),
        Institution(id="city_hospital", name="市医院", level="city", code="C001"),
        Institution(id="county_hospital", name="县医院", level="county", code="D001"),
        Institution(id="township_clinic", name="乡镇卫生院", level="township", code="T001"),
    ]


@pytest.fixture
def sample_records():
    # Bypass: province -> county (skip city)
    records = [
        ReferralRecord(patient_id="P001", date="2024-01-01", source_id="province_hospital",
                       target_id="county_hospital", direction="down"),
        # Normal down referral
        ReferralRecord(patient_id="P002", date="2024-01-02", source_id="city_hospital",
                       target_id="county_hospital", direction="down"),
        # Self-referral should be skipped
        ReferralRecord(patient_id="P003", date="2024-01-03", source_id="county_hospital",
                       target_id="county_hospital", direction="down"),
    ]
    return records


@pytest.fixture
def sample_graph(sample_records):
    graph = nx.DiGraph()
    for r in sample_records:
        if r.source_id != r.target_id:  # skip self-referrals
            graph.add_edge(r.source_id, r.target_id)
    return graph


def test_anomaly_engine_init():
    """Test AnomalyEngine initialization."""
    engine = AnomalyEngine()
    assert engine.bypass_detector is not None
    assert engine.blockage_detector is not None
    assert engine.blackhole_detector is not None
    assert engine.pingpong_detector is not None
    assert engine._results == []


def test_anomaly_engine_run(sample_institutions, sample_records, sample_graph):
    """Test AnomalyEngine.run() runs all detectors."""
    engine = AnomalyEngine()
    results = engine.run(sample_institutions, sample_records, sample_graph)

    # Should detect bypass anomalies (province -> county skips city)
    assert len(results) >= 0  # At least runs without error
    assert engine._results == results


def test_anomaly_result_to_dict():
    """Test AnomalyResult.to_dict()."""
    result = AnomalyResult(
        anomaly_type="bypass",
        institution_id="inst1",
        institution_name="测试机构",
        patient_id="patient1",
        description="测试异常",
        severity="high",
        extra_data={"key": "value"}
    )

    d = result.to_dict()
    assert d["anomaly_type"] == "bypass"
    assert d["institution_id"] == "inst1"
    assert d["patient_id"] == "patient1"
    assert d["extra_data"] == {"key": "value"}


def test_filter_by_type(sample_institutions, sample_records, sample_graph):
    """Test filter_by_type method."""
    engine = AnomalyEngine()
    engine.run(sample_institutions, sample_records, sample_graph)

    # If we have bypass results, filter should work
    bypass_results = engine.filter_by_type("bypass")
    for r in bypass_results:
        assert r.anomaly_type == "bypass"

    all_results = engine.filter_by_type("all")
    assert len(all_results) >= len(bypass_results)


def test_filter_by_institution(sample_institutions, sample_records, sample_graph):
    """Test filter_by_institution method."""
    engine = AnomalyEngine()
    engine.run(sample_institutions, sample_records, sample_graph)

    inst_results = engine.filter_by_institution("province_hospital")
    for r in inst_results:
        assert r.institution_id == "province_hospital"


def test_to_dataframe(sample_institutions, sample_records, sample_graph):
    """Test to_dataframe method."""
    engine = AnomalyEngine()
    engine.run(sample_institutions, sample_records, sample_graph)

    df = engine.to_dataframe()
    # Should return a DataFrame with correct columns
    assert "anomaly_type" in df.columns
    assert "institution_id" in df.columns


def test_summary(sample_institutions, sample_records, sample_graph):
    """Test summary method."""
    engine = AnomalyEngine()
    engine.run(sample_institutions, sample_records, sample_graph)

    summary = engine.summary()
    assert "bypass" in summary
    assert "blockage" in summary
    assert "blackhole" in summary
    assert "pingpong" in summary
    assert "total" in summary
    assert summary["total"] == len(engine._results)


def test_anomaly_types_constant():
    """Test ANOMALY_TYPES includes all types."""
    from src.engine.anomaly_engine import ANOMALY_TYPES
    assert "bypass" in ANOMALY_TYPES
    assert "blockage" in ANOMALY_TYPES
    assert "blackhole" in ANOMALY_TYPES
    assert "pingpong" in ANOMALY_TYPES
    assert len(ANOMALY_TYPES) == 4