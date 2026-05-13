"""Tests for InstitutionNormalizer."""

import pytest
import os
import tempfile
import csv

from src.data.models import Institution, ReferralRecord
from src.data.normalizer import InstitutionNormalizer, NormalizationConfig


class TestInstitutionNormalizer:
    """Test suite for InstitutionNormalizer."""

    @pytest.fixture
    def sample_institutions(self):
        """创建示例机构数据。"""
        return [
            Institution(id="I001", name="省医院", level="province", code="PROV001"),
            Institution(id="I002", name="市医院", level="city", code="CITY002"),
            Institution(id="I003", name="县医院", level="county", code="CTY003"),
            Institution(id="I004", name="乡镇卫生院", level="township", code="TSHP004"),
            Institution(id="I005", name="社区卫生中心", level="community", code="COMM005"),
        ]

    @pytest.fixture
    def normalizer(self, sample_institutions):
        """创建已建立映射的标准化器。"""
        normalizer = InstitutionNormalizer()
        normalizer.build_mapping(sample_institutions)
        return normalizer

    def test_build_mapping(self, sample_institutions):
        """测试建立编码映射。"""
        normalizer = InstitutionNormalizer()
        normalizer.build_mapping(sample_institutions)

        stats = normalizer.get_mapping_stats()
        assert stats["total_institutions"] == 5
        assert stats["total_codes"] == 5

    def test_normalize_code_basic(self, normalizer):
        """测试基本编码标准化。"""
        assert normalizer.normalize_code("PROV001") == "PROV001"
        assert normalizer.normalize_code("prov001") == "PROV001"
        assert normalizer.normalize_code("  PROV001  ") == "PROV001"
        assert normalizer.normalize_code("PROV001 ") == "PROV001"

    def test_normalize_code_with_spaces(self, normalizer):
        """测试去除空格和特殊空白字符。"""
        assert normalizer.normalize_code("P R O V 0 0 1") == "PROV001"
        assert normalizer.normalize_code("PROV\u3000001") == "PROV001"
        assert normalizer.normalize_code("PROV\t001") == "PROV001"

    def test_normalize_code_case_insensitive(self, normalizer):
        """测试大小写不敏感。"""
        assert normalizer.normalize_code("prov001") == "PROV001"
        assert normalizer.normalize_code("Prov001") == "PROV001"
        assert normalizer.normalize_code("PROV001") == "PROV001"

    def test_get_id_by_code(self, normalizer):
        """测试根据编码获取ID。"""
        assert normalizer.get_id_by_code("PROV001") == "I001"
        assert normalizer.get_id_by_code("prov001") == "I001"
        assert normalizer.get_id_by_code("CITY002") == "I002"

    def test_get_id_by_code_not_found(self, normalizer):
        """测试未知编码返回None。"""
        assert normalizer.get_id_by_code("UNKNOWN") is None

    def test_get_institution(self, normalizer):
        """测试根据ID获取机构信息。"""
        inst = normalizer.get_institution("I001")
        assert inst is not None
        assert inst.name == "省医院"
        assert inst.level == "province"

    def test_get_institution_not_found(self, normalizer):
        """测试未知ID返回None。"""
        assert normalizer.get_institution("UNKNOWN") is None

    def test_code_exists(self, normalizer):
        """测试编码是否存在。"""
        assert normalizer.code_exists("PROV001") is True
        assert normalizer.code_exists("prov001") is True
        assert normalizer.code_exists("UNKNOWN") is False

    def test_normalize_records(self, normalizer):
        """测试批量标准化转诊记录。"""
        records = [
            ReferralRecord(
                patient_id="P001",
                date="2024-01-01",
                source_id="PROV001",
                target_id="CITY002",
                direction="down"
            ),
            ReferralRecord(
                patient_id="P002",
                date="2024-01-02",
                source_id="I003",
                target_id="CTY003",
                direction="down"
            ),
        ]

        normalized = normalizer.normalize_records(records)

        assert len(normalized) == 2
        # PROV001 -> I001, CITY002 -> I002
        assert normalized[0].source_id == "I001"
        assert normalized[0].target_id == "I002"
        # I003 和 CTY003 都能找到对应 ID
        assert normalized[1].source_id == "I003"
        assert normalized[1].target_id == "I003"

    def test_normalize_records_with_unknown_code(self, normalizer):
        """测试未知编码抛出异常。"""
        records = [
            ReferralRecord(
                patient_id="P001",
                date="2024-01-01",
                source_id="UNKNOWN",
                target_id="CITY002",
                direction="down"
            ),
        ]

        with pytest.raises(ValueError, match="未知机构编码"):
            normalizer.normalize_records(records)

    def test_build_mapping_duplicate_code(self, sample_institutions):
        """测试重复编码抛出异常。"""
        # 创建有重复编码的机构
        institutions = [
            Institution(id="I001", name="省医院", level="province", code="PROV001"),
            Institution(id="I002", name="市医院", level="city", code="PROV001"),  # 重复编码
        ]
        normalizer = InstitutionNormalizer()

        with pytest.raises(ValueError, match="标准化后编码重复"):
            normalizer.build_mapping(institutions)

    def test_normalization_config(self):
        """测试自定义标准化配置。"""
        config = NormalizationConfig(
            chars_to_remove=["-", "_"],
            char_replacements={"A": "a"},
            case_insensitive=True
        )
        normalizer = InstitutionNormalizer(config)

        # 应该去除 - 和 _
        assert normalizer.normalize_code("PRO-V_001") == "PROV001"
        # A 应该替换为 a，但之后大写化，所以仍然是 A
        # 因为 case_insensitive=True，最终会大写，所以看不出替换效果
        # 这里我们测试不同的场景
        assert normalizer.normalize_code("prov001") == "PROV001"


class TestNormalizationConfig:
    """Test suite for NormalizationConfig."""

    def test_default_config(self):
        """测试默认配置。"""
        config = NormalizationConfig()
        assert config.case_insensitive is True
        assert config.chars_to_remove == []
        assert config.char_replacements == {}

    def test_custom_config(self):
        """测试自定义配置。"""
        config = NormalizationConfig(
            chars_to_remove=["-"],
            char_replacements={"A": "B"},
            case_insensitive=False
        )
        assert config.chars_to_remove == ["-"]
        assert config.char_replacements == {"A": "B"}
        assert config.case_insensitive is False
