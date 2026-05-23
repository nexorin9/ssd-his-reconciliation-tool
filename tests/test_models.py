"""Tests for Pydantic data models."""
import pytest
from datetime import date
from pydantic import ValidationError
from src.data.models import SPDRecord, HISRecord, AnomalyRecord


class TestSPDRecord:
    """Test SPDRecord model validation"""

    def test_valid_spd_record(self):
        """Test valid SPD record creation"""
        record = SPDRecord(
            lot_number="LOT20240115",
            item_name="一次性注射器",
            specification="5ml",
            quantity=100,
            in_date="2024-01-15",
            supplier="某医疗器械公司"
        )
        assert record.lot_number == "LOT20240115"
        assert record.quantity == 100
        assert record.in_date == date(2024, 1, 15)

    def test_whitespace_stripping(self):
        """Test whitespace is stripped from string fields"""
        record = SPDRecord(
            lot_number="  LOT20240115  ",
            item_name="  一次性注射器  ",
            specification="  5ml  ",
            quantity=100,
            in_date="2024-01-15",
            supplier="  某医疗器械公司  "
        )
        assert record.lot_number == "LOT20240115"
        assert record.item_name == "一次性注射器"
        assert record.supplier == "某医疗器械公司"

    def test_quantity_must_be_positive(self):
        """Test quantity must be greater than 0"""
        with pytest.raises(ValidationError) as exc_info:
            SPDRecord(
                lot_number="LOT20240115",
                item_name="一次性注射器",
                specification="5ml",
                quantity=0,
                in_date="2024-01-15",
                supplier="某医疗器械公司"
            )
        assert "greater than 0" in str(exc_info.value)

    def test_date_parsing_formats(self):
        """Test various date format parsing"""
        # YYYY-MM-DD format
        record1 = SPDRecord(
            lot_number="LOT1", item_name="A", specification="A",
            quantity=1, in_date="2024-01-15", supplier="S"
        )
        assert record1.in_date == date(2024, 1, 15)

        # YYYY/MM/DD format
        record2 = SPDRecord(
            lot_number="LOT2", item_name="A", specification="A",
            quantity=1, in_date="2024/01/15", supplier="S"
        )
        assert record2.in_date == date(2024, 1, 15)


class TestHISRecord:
    """Test HISRecord model validation"""

    def test_valid_his_record(self):
        """Test valid HIS record creation"""
        record = HISRecord(
            lot_number="LOT20240115",
            item_name="一次性注射器",
            specification="5ml",
            quantity=95,
            charge_date="2024-01-18",
            dept="内科",
            patient_id="<PATIENT_001>"
        )
        assert record.lot_number == "LOT20240115"
        assert record.quantity == 95
        assert record.charge_date == date(2024, 1, 18)
        assert record.dept == "内科"

    def test_patient_id_not_validated(self):
        """Test patient_id accepts any string (no PII validation in model)"""
        record = HISRecord(
            lot_number="LOT1", item_name="A", specification="A",
            quantity=1, charge_date="2024-01-15",
            dept="D", patient_id="<EXAMPLE_PATIENT>"
        )
        assert record.patient_id == "<EXAMPLE_PATIENT>"


class TestAnomalyRecord:
    """Test AnomalyRecord model validation"""

    def test_valid_anomaly_record(self):
        """Test valid anomaly record creation"""
        record = AnomalyRecord(
            anomaly_id="ANOM001",
            lot_number="LOT20240115",
            item_name="一次性注射器",
            spc_qty=100,
            his_qty=95,
            diff_type="QUANTITY_MISMATCH",
            diff_note="SPD入库100，HIS计费95",
            spc_in_date=date(2024, 1, 15),
            his_charge_date=date(2024, 1, 18)
        )
        assert record.diff_type == "QUANTITY_MISMATCH"

    def test_diff_type_uppercase(self):
        """Test diff_type is converted to uppercase"""
        record = AnomalyRecord(
            anomaly_id="ANOM001",
            lot_number="LOT1", item_name="A",
            spc_qty=100, his_qty=90,
            diff_type="quantity_mismatch",
            diff_note="test"
        )
        assert record.diff_type == "QUANTITY_MISMATCH"

    def test_invalid_diff_type(self):
        """Test invalid diff_type raises ValidationError"""
        with pytest.raises(ValidationError) as exc_info:
            AnomalyRecord(
                anomaly_id="ANOM001",
                lot_number="LOT1", item_name="A",
                spc_qty=100, his_qty=90,
                diff_type="INVALID_TYPE",
                diff_note="test"
            )
        assert "diff_type must be one of" in str(exc_info.value)

    def test_all_valid_diff_types(self):
        """Test all four valid diff types are accepted"""
        valid_types = ['LOT_MISSING', 'QUANTITY_MISMATCH', 'SPEC_MISMATCH', 'TIME_GAP']
        for diff_type in valid_types:
            record = AnomalyRecord(
                anomaly_id=f"ANOM_{diff_type}",
                lot_number="LOT1", item_name="A",
                spc_qty=100, his_qty=90,
                diff_type=diff_type,
                diff_note="test"
            )
            assert record.diff_type == diff_type

    def test_optional_date_fields(self):
        """Test optional date fields can be None"""
        record = AnomalyRecord(
            anomaly_id="ANOM001",
            lot_number="LOT1", item_name="A",
            spc_qty=100, his_qty=90,
            diff_type="LOT_MISSING",
            diff_note="批号缺失",
            spc_in_date=None,
            his_charge_date=None
        )
        assert record.spc_in_date is None
        assert record.his_charge_date is None