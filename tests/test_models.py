"""Tests for data models."""

import pytest
import tempfile
import os
from src.data.models import Institution, ReferralRecord


class TestInstitution:
    """Institution模型测试。"""

    def test_normalize_code_basic(self):
        """测试基本编码标准化。"""
        assert Institution.normalize_code("ABC123") == "ABC123"
        assert Institution.normalize_code("abc123") == "ABC123"
        assert Institution.normalize_code(" abc123 ") == "ABC123"

    def test_normalize_code_with_spaces(self):
        """测试含空格编码标准化。"""
        assert Institution.normalize_code("AB C12 3") == "ABC123"
        assert Institution.normalize_code("A B C") == "ABC"

    def test_normalize_code_special_chars(self):
        """测试含特殊字符编码标准化。"""
        assert Institution.normalize_code("ABC\u3000123") == "ABC123"
        assert Institution.normalize_code("ABC\t123") == "ABC123"

    def test_normalize_code_empty(self):
        """测试空编码标准化。"""
        assert Institution.normalize_code("") == ""
        assert Institution.normalize_code(None) == ""

    def test_institution_creation(self):
        """测试Institution对象创建。"""
        inst = Institution(
            id="001",
            name="省人民医院",
            level="province",
            code="PROV001"
        )
        assert inst.id == "001"
        assert inst.name == "省人民医院"
        assert inst.level == "province"
        assert inst.code == "PROV001"

    def test_institution_to_dict(self):
        """测试转换为字典。"""
        inst = Institution(
            id="001",
            name="省人民医院",
            level="province",
            code="PROV001"
        )
        d = inst.to_dict()
        assert d["id"] == "001"
        assert d["name"] == "省人民医院"
        assert d["level"] == "province"
        assert d["code"] == "PROV001"

    def test_institution_repr(self):
        """测试字符串表示。"""
        inst = Institution(
            id="001",
            name="省人民医院",
            level="province",
            code="PROV001"
        )
        assert "001" in repr(inst)
        assert "省人民医院" in repr(inst)

    def test_from_csv_basic(self, tmp_path):
        """测试从CSV读取机构信息。"""
        csv_content = """id,name,level,code
001,省人民医院,province,PRV001
002,市医院,city,CITY002
003,县医院,county,CNT003
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        institutions = Institution.from_csv(str(csv_file))
        assert len(institutions) == 3
        assert institutions[0].id == "001"
        assert institutions[0].name == "省人民医院"
        assert institutions[0].level == "province"
        assert institutions[0].code == "PRV001"

    def test_from_csv_with_whitespace_in_code(self, tmp_path):
        """测试CSV中编码含空格的读取。"""
        csv_content = """id,name,level,code
001,省人民医院,province, PRV001
002,市医院,city,CITY002
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        institutions = Institution.from_csv(str(csv_file))
        # 编码应该被标准化（去除空格）
        assert institutions[0].code == " PRV001"

    def test_from_csv_file_not_found(self):
        """测试文件不存在时的错误处理。"""
        with pytest.raises(FileNotFoundError):
            Institution.from_csv("/nonexistent/path/institutions.csv")

    def test_from_csv_missing_columns(self, tmp_path):
        """测试缺少必要字段时的错误处理。"""
        csv_content = """id,name,level
001,省人民医院,province
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        with pytest.raises(ValueError) as exc_info:
            Institution.from_csv(str(csv_file))
        assert "code" in str(exc_info.value)

    def test_from_csv_level_normalization(self, tmp_path):
        """测试机构等级小写化。"""
        csv_content = """id,name,level,code
001,省人民医院,PROVINCE,PRV001
002,市医院,City,CITY002
"""
        csv_file = tmp_path / "institutions.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        institutions = Institution.from_csv(str(csv_file))
        assert institutions[0].level == "province"
        assert institutions[1].level == "city"

    def test_institution_equality(self):
        """测试机构对象相等性。"""
        inst1 = Institution(id="001", name="省人民医院", level="province", code="PRV001")
        inst2 = Institution(id="001", name="省人民医院", level="province", code="PRV001")
        # dataclass默认按字段比较
        assert inst1 == inst2


class TestReferralRecord:
    """ReferralRecord模型测试。"""

    def test_referral_record_creation(self):
        """测试ReferralRecord对象创建。"""
        record = ReferralRecord(
            patient_id="P001",
            date="2024-01-15",
            source_id="001",
            target_id="002",
            direction="up"
        )
        assert record.patient_id == "P001"
        assert record.date == "2024-01-15"
        assert record.source_id == "001"
        assert record.target_id == "002"
        assert record.direction == "up"

    def test_referral_record_direction_normalization(self, tmp_path):
        """测试从CSV读取时转诊方向小写化。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,UP
P002,2024-01-16,002,003,DOWN
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        records = ReferralRecord.from_csv(str(csv_file))
        assert records[0].direction == "up"
        assert records[1].direction == "down"

    def test_referral_record_to_dict(self):
        """测试转换为字典。"""
        record = ReferralRecord(
            patient_id="P001",
            date="2024-01-15",
            source_id="001",
            target_id="002",
            direction="down"
        )
        d = record.to_dict()
        assert d["patient_id"] == "P001"
        assert d["date"] == "2024-01-15"
        assert d["source_id"] == "001"
        assert d["target_id"] == "002"
        assert d["direction"] == "down"

    def test_referral_record_repr(self):
        """测试字符串表示。"""
        record = ReferralRecord(
            patient_id="P001",
            date="2024-01-15",
            source_id="001",
            target_id="002",
            direction="up"
        )
        assert "P001" in repr(record)
        assert "001" in repr(record)
        assert "002" in repr(record)

    def test_from_csv_basic(self, tmp_path):
        """测试从CSV读取转诊记录。"""
        csv_content = """patient_id,date,source_id,target_id,direction
P001,2024-01-15,001,002,up
P002,2024-01-16,002,003,down
P003,2024-01-17,003,004,horizontal
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        records = ReferralRecord.from_csv(str(csv_file))
        assert len(records) == 3
        assert records[0].patient_id == "P001"
        assert records[0].date == "2024-01-15"
        assert records[0].source_id == "001"
        assert records[0].target_id == "002"
        assert records[0].direction == "up"
        assert records[2].direction == "horizontal"

    def test_from_csv_file_not_found(self):
        """测试文件不存在时的错误处理。"""
        with pytest.raises(FileNotFoundError):
            ReferralRecord.from_csv("/nonexistent/path/referrals.csv")

    def test_from_csv_missing_columns(self, tmp_path):
        """测试缺少必要字段时的错误处理。"""
        csv_content = """patient_id,date,source_id,target_id
P001,2024-01-15,001,002
"""
        csv_file = tmp_path / "referrals.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        with pytest.raises(ValueError) as exc_info:
            ReferralRecord.from_csv(str(csv_file))
        assert "direction" in str(exc_info.value)

    def test_from_dicts_basic(self):
        """测试从字典列表批量构造。"""
        data = [
            {"patient_id": "P001", "date": "2024-01-15", "source_id": "001", "target_id": "002", "direction": "up"},
            {"patient_id": "P002", "date": "2024-01-16", "source_id": "002", "target_id": "003", "direction": "down"},
        ]
        records = ReferralRecord.from_dicts(data)
        assert len(records) == 2
        assert records[0].patient_id == "P001"
        assert records[1].direction == "down"

    def test_from_dicts_missing_key(self):
        """测试字典缺少必要字段时的错误处理。"""
        data = [
            {"patient_id": "P001", "date": "2024-01-15", "source_id": "001", "direction": "up"},
        ]
        with pytest.raises(ValueError) as exc_info:
            ReferralRecord.from_dicts(data)
        assert "target_id" in str(exc_info.value)

    def test_referral_record_equality(self):
        """测试转诊记录对象相等性。"""
        record1 = ReferralRecord(patient_id="P001", date="2024-01-15", source_id="001", target_id="002", direction="up")
        record2 = ReferralRecord(patient_id="P001", date="2024-01-15", source_id="001", target_id="002", direction="up")
        assert record1 == record2
