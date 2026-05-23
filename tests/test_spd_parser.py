"""Tests for SPD CSV parser."""
import pytest
from datetime import date
from src.data.spd_parser import SPDCSVParser, ParseResult


class TestSPDCSVParser:
    """Test SPD CSV parser."""

    def test_parse_valid_csv_string(self):
        """Test parsing valid CSV string."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,一次性注射器,5ml,100,2024-01-15,某医疗器械公司
LOT002,纱布,10cm*10cm,200,2024-01-16,某敷料公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 2
        assert result.success_count == 2
        assert result.error_count == 0
        assert len(result.records) == 2

        assert result.records[0].lot_number == "LOT001"
        assert result.records[0].item_name == "一次性注射器"
        assert result.records[0].quantity == 100
        assert result.records[0].in_date == date(2024, 1, 15)

    def test_parse_with_missing_lot_number(self):
        """Test parsing CSV with missing lot number (empty string tracked)."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
,一次性注射器,5ml,100,2024-01-15,某医疗器械公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        # Empty lot_number is accepted (Pydantic model doesn't reject empty strings)
        # The lot_missing flag is tracked by downstream logic, not at parse level
        assert result.total_rows == 1
        assert len(result.records) == 1
        assert result.records[0].lot_number == ""

    def test_parse_with_whitespace(self):
        """Test parsing CSV with extra whitespace - fields are stripped."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
  LOT001  ,  一次性注射器  ,  5ml  ,  100  ,  2024-01-15  ,  某医疗器械公司  """
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        # Whitespace is stripped by Pydantic validator
        assert result.success_count == 1
        assert result.records[0].lot_number == "LOT001"
        assert result.records[0].item_name == "一次性注射器"

    def test_parse_quantity_must_be_positive(self):
        """Test quantity validation (must be > 0)."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,一次性注射器,5ml,0,2024-01-15,某医疗器械公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        assert result.error_count == 1

    def test_parse_alternate_column_names(self):
        """Test parsing with alternate column name aliases."""
        csv_content = """批号,耗材名称,规格型号,数量,入库日期,供应商
LOT001,一次性注射器,5ml,100,2024-01-15,某医疗器械公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        assert result.success_count == 1
        assert result.records[0].lot_number == "LOT001"

    def test_parse_date_formats(self):
        """Test various date formats."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,注射器,5ml,100,2024-01-15,某公司
LOT002,纱布,10cm,200,2024/01/16,某公司
LOT003,棉球,20g,300,20240117,某公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        assert result.success_count == 3
        assert result.records[0].in_date == date(2024, 1, 15)
        assert result.records[1].in_date == date(2024, 1, 16)
        assert result.records[2].in_date == date(2024, 1, 17)

    def test_parse_multiple_records(self):
        """Test that multiple valid records are parsed correctly."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,注射器,5ml,100,2024-01-15,某公司
LOT002,纱布,10cm,200,2024-01-16,某公司
LOT003,棉球,20g,300,2024-01-17,某公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 3
        assert result.success_count == 3
        assert len(result.records) == 3

    def test_parse_file_not_found(self):
        """Test parsing non-existent file."""
        parser = SPDCSVParser()
        result = parser.parse_file("/nonexistent/path/file.csv")

        assert result.total_rows == 0
        assert result.success_count == 0
        assert result.error_count == 1
        assert "不存在" in result.errors[0]

    def test_parse_empty_csv(self):
        """Test parsing empty CSV content."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        assert result.total_rows == 0
        assert result.success_count == 0

    def test_normalize_row_preserves_data(self):
        """Test that normalization preserves data integrity."""
        csv_content = """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,一次性注射器,5ml,100,2024-01-15,某医疗器械公司"""
        parser = SPDCSVParser()
        result = parser.parse_string(csv_content)

        rec = result.records[0]
        assert rec.lot_number == "LOT001"
        assert rec.item_name == "一次性注射器"
        assert rec.specification == "5ml"
        assert rec.quantity == 100
        assert rec.supplier == "某医疗器械公司"