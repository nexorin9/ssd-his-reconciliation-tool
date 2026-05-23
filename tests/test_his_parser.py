"""Tests for HIS CSV parser."""
import pytest
from datetime import date
from src.data.his_parser import HISCSVParser, HISParseResult


class TestHISCSVParser:
    """Test HIS CSV parser."""

    def test_parse_valid_csv_string(self):
        """Test parsing valid HIS CSV string."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,一次性注射器,5ml,95,2024-01-18,内科,<PATIENT_001>
LOT002,纱布,10cm*10cm,200,2024-01-19,外科,<PATIENT_002>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 2
        assert result.success_count == 2
        assert result.error_count == 0
        assert len(result.records) == 2

        assert result.records[0].lot_number == "LOT001"
        assert result.records[0].item_name == "一次性注射器"
        assert result.records[0].quantity == 95
        assert result.records[0].charge_date == date(2024, 1, 18)
        assert result.records[0].dept == "内科"

    def test_parse_with_missing_lot_number(self):
        """Test parsing CSV with missing lot number - accepted as empty string."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
,一次性注射器,5ml,95,2024-01-18,内科,<PATIENT_001>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 1
        assert len(result.records) == 1
        assert result.records[0].lot_number == ""

    def test_parse_with_whitespace(self):
        """Test parsing CSV with extra whitespace - fields are stripped."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
  LOT001  ,  一次性注射器  ,  5ml  ,  95  ,  2024-01-18  ,  内科  ,  <PATIENT_001>  """
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.success_count == 1
        assert result.records[0].lot_number == "LOT001"
        assert result.records[0].item_name == "一次性注射器"

    def test_parse_quantity_must_be_positive(self):
        """Test quantity validation (must be > 0)."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,一次性注射器,5ml,0,2024-01-18,内科,<PATIENT_001>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.error_count == 1

    def test_parse_alternate_column_names(self):
        """Test parsing with alternate column name aliases."""
        csv_content = """批号,耗材名称,规格型号,数量,计费日期,科室,患者id
LOT001,一次性注射器,5ml,95,2024-01-18,内科,<PATIENT_001>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.success_count == 1
        assert result.records[0].lot_number == "LOT001"

    def test_parse_date_formats(self):
        """Test various date formats."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,注射器,5ml,95,2024-01-15,内科,<PATIENT_001>
LOT002,纱布,10cm,200,2024/01/16,外科,<PATIENT_002>
LOT003,棉球,20g,300,20240117,儿科,<PATIENT_003>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.success_count == 3
        assert result.records[0].charge_date == date(2024, 1, 15)
        assert result.records[1].charge_date == date(2024, 1, 16)
        assert result.records[2].charge_date == date(2024, 1, 17)

    def test_parse_multiple_records(self):
        """Test that multiple valid records are parsed correctly."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,注射器,5ml,95,2024-01-15,内科,<PATIENT_001>
LOT002,纱布,10cm,200,2024-01-16,外科,<PATIENT_002>
LOT003,棉球,20g,300,2024-01-17,儿科,<PATIENT_003>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 3
        assert result.success_count == 3
        assert len(result.records) == 3

    def test_parse_file_not_found(self):
        """Test parsing non-existent file."""
        parser = HISCSVParser()
        result = parser.parse_file("/nonexistent/path/file.csv")

        assert result.total_rows == 0
        assert result.success_count == 0
        assert result.error_count == 1
        assert "不存在" in result.errors[0]

    def test_parse_empty_csv(self):
        """Test parsing empty CSV content."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 0
        assert result.success_count == 0

    def test_normalize_row_preserves_data(self):
        """Test that normalization preserves data integrity."""
        csv_content = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,一次性注射器,5ml,95,2024-01-18,内科,<PATIENT_001>"""
        parser = HISCSVParser()
        result = parser.parse_string(csv_content)

        rec = result.records[0]
        assert rec.lot_number == "LOT001"
        assert rec.item_name == "一次性注射器"
        assert rec.specification == "5ml"
        assert rec.quantity == 95
        assert rec.dept == "内科"
        assert rec.patient_id == "<PATIENT_001>"