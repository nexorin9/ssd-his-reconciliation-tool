"""Tests for reconciliation engine."""
import pytest
from datetime import datetime
from src.engine.reconciler import ReconcileEngine
from src.data.models import SPDRecord, HISRecord


class TestReconcileEngine:
    """Test cases for ReconcileEngine class."""

    @pytest.fixture
    def sample_spd_csv(self):
        """Sample SPD CSV content."""
        return """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,注射器,5ml,100,2024-01-15,供应商A
LOT002,输液器,成人型,50,2024-01-16,供应商B
<EXAMPLE_LOT>,采血管,10ml,75,2024-01-17,供应商C"""

    @pytest.fixture
    def sample_his_csv(self):
        """Sample HIS CSV content."""
        return """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,注射器,5ml,95,2024-01-16,内科,<EXAMPLE_PATIENT_001>
LOT002,输液器,成人型,50,2024-01-17,外科,<EXAMPLE_PATIENT_002>
LOT003,采血管,10ml,70,2024-01-18,急诊,<EXAMPLE_PATIENT_003>"""

    def test_engine_initialization(self):
        """Test ReconcileEngine can be initialized."""
        engine = ReconcileEngine()
        assert engine.spd_records == []
        assert engine.his_records == []
        assert engine.anomalies == []

    def test_load_data_from_strings(self, sample_spd_csv, sample_his_csv):
        """Test loading data from CSV strings."""
        engine = ReconcileEngine()
        spd_errors, his_errors = engine.load_data_from_strings(sample_spd_csv, sample_his_csv)

        assert len(spd_errors) == 0
        assert len(his_errors) == 0
        assert len(engine.spd_records) == 3
        assert len(engine.his_records) == 3

    def test_spd_record_parsing(self, sample_spd_csv):
        """Test SPD record fields are parsed correctly."""
        engine = ReconcileEngine()
        engine.load_data_from_strings(sample_spd_csv, "")

        # First record has lot number
        assert engine.spd_records[0].lot_number == "LOT001"
        assert engine.spd_records[0].item_name == "注射器"
        assert engine.spd_records[0].quantity == 100

        # Third record has example placeholder lot number
        assert engine.spd_records[2].lot_number == "<EXAMPLE_LOT>"

    def test_his_record_parsing(self, sample_his_csv):
        """Test HIS record fields are parsed correctly."""
        engine = ReconcileEngine()
        engine.load_data_from_strings("", sample_his_csv)

        assert engine.his_records[0].lot_number == "LOT001"
        assert engine.his_records[0].dept == "内科"
        assert engine.his_records[0].patient_id == "<EXAMPLE_PATIENT_001>"

    def test_fallback_reconciliation(self, sample_spd_csv, sample_his_csv):
        """Test fallback reconciliation when Go matching unavailable."""
        engine = ReconcileEngine(spec_threshold=0.7, time_window_days=7)
        engine.load_data_from_strings(sample_spd_csv, sample_his_csv)

        # Run reconciliation (will use fallback since Go not available)
        anomalies = engine.reconcile()

        # Should detect some anomalies
        assert len(anomalies) > 0

    def test_anomaly_detection_lot_missing(self):
        """Test anomaly detection for missing lot numbers."""
        engine = ReconcileEngine()
        # SPD with only example lot record (recognized as missing)
        spd_csv = """lot_number,item_name,specification,quantity,in_date,supplier
<EXAMPLE_LOT>,采血管,10ml,75,2024-01-17,供应商C"""

        his_csv = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT003,采血管,10ml,70,2024-01-18,急诊,<EXAMPLE_PATIENT_003>"""

        engine.load_data_from_strings(spd_csv, his_csv)
        anomalies = engine.reconcile()

        # Should detect lot missing anomaly
        lot_missing_anomalies = [a for a in anomalies if a.diff_type == "LOT_MISSING"]
        assert len(lot_missing_anomalies) > 0

    def test_quantity_mismatch_detection(self):
        """Test detection of quantity mismatches."""
        engine = ReconcileEngine()

        spd_csv = """lot_number,item_name,specification,quantity,in_date,supplier
LOT001,注射器,5ml,100,2024-01-15,供应商A"""

        his_csv = """lot_number,item_name,specification,quantity,charge_date,dept,patient_id
LOT001,注射器,5ml,95,2024-01-16,内科,<EXAMPLE_PATIENT_001>"""

        engine.load_data_from_strings(spd_csv, his_csv)
        anomalies = engine.reconcile()

        # Should detect quantity mismatch (100 vs 95)
        qty_mismatch = [a for a in anomalies if a.diff_type == "QUANTITY_MISMATCH"]
        assert len(qty_mismatch) > 0

    def test_stats_calculation(self, sample_spd_csv, sample_his_csv):
        """Test statistics calculation."""
        engine = ReconcileEngine()
        engine.load_data_from_strings(sample_spd_csv, sample_his_csv)
        engine.reconcile()

        stats = engine.get_stats()

        assert stats["total_spd_records"] == 3
        assert stats["total_his_records"] == 3
        assert "anomalies_by_type" in stats
        assert "match_rate" in stats

    def test_find_spd_record(self, sample_spd_csv):
        """Test finding SPD record by lot number."""
        engine = ReconcileEngine()
        engine.load_data_from_strings(sample_spd_csv, "")

        found = engine._find_spd_record("LOT001")
        assert found is not None
        assert found.item_name == "注射器"

        not_found = engine._find_spd_record("NONEXISTENT")
        assert not_found is None

    def test_find_his_record(self, sample_his_csv):
        """Test finding HIS record by lot number."""
        engine = ReconcileEngine()
        engine.load_data_from_strings("", sample_his_csv)

        found = engine._find_his_record("LOT002")
        assert found is not None
        assert found.dept == "外科"

    def test_anomaly_id_generation(self):
        """Test anomaly ID generation is unique."""
        engine = ReconcileEngine()
        # Clear any existing anomalies first
        engine.anomalies = []

        id1 = engine._generate_anomaly_id()
        # Simulate appending an anomaly (as would happen in real usage)
        engine.anomalies.append(None)
        id2 = engine._generate_anomaly_id()

        assert id1 != id2
        assert id1 == "ANOM-0001"
        assert id2 == "ANOM-0002"

    def test_classify_anomaly_context(self):
        """Test anomaly context creation."""
        spd_rec = SPDRecord(
            lot_number="LOT001",
            item_name="注射器",
            specification="5ml",
            quantity=100,
            in_date=datetime(2024, 1, 15).date(),
            supplier="供应商A"
        )

        engine = ReconcileEngine()
        ctx = engine.classify_anomaly(
            spd_rec, None, matched=False, spec_score=0.5
        )

        assert ctx.lot_missing is True
        assert ctx.spc_qty == 100
        assert ctx.spec_score == 0.5

    def test_classify_anomaly_with_matched_record(self):
        """Test anomaly context with matched HIS record."""
        spd_rec = SPDRecord(
            lot_number="LOT001",
            item_name="注射器",
            specification="5ml",
            quantity=100,
            in_date=datetime(2024, 1, 15).date(),
            supplier="供应商A"
        )

        his_rec = HISRecord(
            lot_number="LOT001",
            item_name="注射器",
            specification="5ml",
            quantity=95,
            charge_date=datetime(2024, 1, 16).date(),
            dept="内科",
            patient_id="P001"
        )

        engine = ReconcileEngine()
        ctx = engine.classify_anomaly(
            spd_rec, his_rec, matched=True, spec_score=0.9
        )

        # lot_missing checks if lot is empty or placeholder
        assert ctx.lot_missing is False
        assert ctx.spc_qty == 100
        assert ctx.his_qty == 95
        assert ctx.days_diff == 1  # 1 day difference

    def test_reconcile_with_empty_data(self):
        """Test reconciliation with no data."""
        engine = ReconcileEngine()
        anomalies = engine.reconcile()

        assert len(anomalies) == 0

    def test_go_invoker_unavailable_fallback(self, sample_spd_csv, sample_his_csv):
        """Test fallback when Go executable is not available."""
        engine = ReconcileEngine(go_exe_path="/nonexistent/path/ssd-reconciler")
        engine.load_data_from_strings(sample_spd_csv, sample_his_csv)

        # Should gracefully fallback to simple matching
        anomalies = engine.reconcile()

        # Should still produce results
        assert isinstance(anomalies, list)