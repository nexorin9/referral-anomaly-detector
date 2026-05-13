"""Tests for data importer."""

import pytest
import tempfile
import os
from src.data.importer import ReferralDataset, DataValidationError


class TestReferralDatasetLoadInstitutions:
    """load_institutions 方法测试。"""

    def test_load_institutions_basic(self, tmp_path):
        """测试基本加载功能。"""
        csv_content = """id,name,level,code
001,省人民医院,province,PRV001
002,市医院,city,CITY002
003,县医院,county,CNT003
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        institutions = dataset.load_institutions(str(csv_file))

        assert len(institutions) == 3
        assert len(dataset.institutions) == 3
        assert institutions[0].name == "省人民医院"
        assert institutions[0].level == "province"

    def test_load_institutions_file_not_found(self):
        """测试文件不存在时抛出正确错误。"""
        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_institutions("/nonexistent/institutions.csv")
        assert "不存在" in str(exc_info.value)

    def test_load_institutions_invalid_level(self, tmp_path):
        """测试无效机构等级时抛出错误。"""
        csv_content = """id,name,level,code
001,某机构,invalid_level,CODE001
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_institutions(str(csv_file))
        assert "等级无效" in str(exc_info.value)

    def test_load_institutions_duplicate_code(self, tmp_path):
        """测试重复编码时抛出错误。"""
        csv_content = """id,name,level,code
001,机构A,province,DUP001
002,机构B,city,DUP001
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_institutions(str(csv_file))
        assert "不唯一" in str(exc_info.value)

    def test_load_institutions_duplicate_id(self, tmp_path):
        """测试重复ID时抛出错误。"""
        csv_content = """id,name,level,code
001,机构A,province,CODE001
001,机构B,city,CODE002
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_institutions(str(csv_file))
        assert "不唯一" in str(exc_info.value)


class TestReferralDatasetLoadReferrals:
    """load_referrals 方法测试。"""

    def test_load_referrals_basic(self, tmp_path):
        """测试基本加载功能。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,up
P002,2024-01-16,002,003,down
P003,2024-01-17,003,004,horizontal
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        records = dataset.load_referrals(str(csv_file))

        assert len(records) == 3
        assert len(dataset.referrals) == 3
        assert records[0].patient_id == "P001"
        assert records[0].direction == "up"

    def test_load_referrals_file_not_found(self):
        """测试文件不存在时抛出正确错误。"""
        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_referrals("/nonexistent/referrals.csv")
        assert "不存在" in str(exc_info.value)

    def test_load_referrals_invalid_date(self, tmp_path):
        """测试无效日期格式时抛出错误。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-13-45,001,002,up
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_referrals(str(csv_file))
        assert "日期格式无效" in str(exc_info.value)

    def test_load_referrals_invalid_direction(self, tmp_path):
        """测试无效转诊方向时抛出错误。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,invalid
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_referrals(str(csv_file))
        assert "转诊方向无效" in str(exc_info.value)

    def test_load_referrals_same_source_target(self, tmp_path):
        """测试转出转入机构相同时抛出错误。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,001,up
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        with pytest.raises(DataValidationError) as exc_info:
            dataset.load_referrals(str(csv_file))
        assert "机构相同" in str(exc_info.value)


class TestReferralDatasetStatistics:
    """统计方法测试。"""

    def test_get_statistics(self, tmp_path):
        """测试获取统计信息。"""
        inst_content = """id,name,level,code
001,省人民医院,province,PRV001
002,市医院,city,CITY002
"""
        ref_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,up
P002,2024-01-16,001,002,down
"""
        inst_file = tmp_path / "institutions.csv"
        ref_file = tmp_path / "referrals.csv"
        inst_file.write_text(inst_content, encoding="utf-8")
        ref_file.write_text(ref_content, encoding="utf-8")

        dataset = ReferralDataset()
        dataset.load_institutions(str(inst_file))
        dataset.load_referrals(str(ref_file))

        stats = dataset.get_statistics()
        assert stats["institution_count"] == 2
        assert stats["referral_count"] == 2

    def test_get_referral_date_range(self, tmp_path):
        """测试获取日期范围。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-01,001,002,up
P002,2024-06-15,002,003,down
P003,2024-03-20,003,004,horizontal
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        dataset.load_referrals(str(csv_file))

        min_date, max_date = dataset.get_referral_date_range()
        assert min_date == "2024-01-01"
        assert max_date == "2024-06-15"

    def test_get_referral_date_range_empty(self):
        """测试无转诊记录时抛出错误。"""
        dataset = ReferralDataset()
        with pytest.raises(ValueError) as exc_info:
            dataset.get_referral_date_range()
        assert "没有转诊记录" in str(exc_info.value)

    def test_get_patient_count(self, tmp_path):
        """测试获取独立患者数。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,up
P001,2024-01-16,002,003,down
P002,2024-01-17,003,004,horizontal
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        dataset.load_referrals(str(csv_file))

        assert dataset.get_patient_count() == 2

    def test_get_direction_stats(self, tmp_path):
        """测试各方向转诊统计。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,up
P002,2024-01-16,001,002,up
P003,2024-01-17,002,003,down
P004,2024-01-18,003,004,horizontal
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        dataset.load_referrals(str(csv_file))

        stats = dataset.get_direction_stats()
        assert stats["up"] == 2
        assert stats["down"] == 1
        assert stats["horizontal"] == 1


class TestReferralDatasetValidLevels:
    """有效机构等级测试。"""

    def test_all_valid_levels(self, tmp_path):
        """测试所有有效等级。"""
        csv_content = """id,name,level,code
001,省医院,province,PRV001
002,市医院,city,CITY002
003,县医院,county,CNT003
004,乡镇卫生院,township,TWN004
005,社区中心,community,COM005
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        institutions = dataset.load_institutions(str(csv_file))
        assert len(institutions) == 5


class TestReferralDatasetValidDirections:
    """有效转诊方向测试。"""

    def test_all_valid_directions(self, tmp_path):
        """测试所有有效方向。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,up
P002,2024-01-16,002,003,down
P003,2024-01-17,003,004,horizontal
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        dataset = ReferralDataset()
        records = dataset.load_referrals(str(csv_file))
        assert len(records) == 3
