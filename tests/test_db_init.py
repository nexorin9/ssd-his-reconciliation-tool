"""Tests for SQLite ledger database module."""
import pytest
import os
import tempfile
import sqlite3
from pathlib import Path

from src.output.ledger_db import (
    init_db, close_db, get_db_path,
    insert_reconcile_run, insert_anomaly,
    query_anomalies, query_reconcile_runs,
    update_cosign_status, export_ledger_csv, reset_database
)


class TestLedgerDB:
    """Test cases for ledger database module."""

    @pytest.fixture
    def db_conn(self):
        """Create a temporary database connection for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_ledger.db")
            conn = init_db(db_path)
            yield conn
            close_db(conn)

    @pytest.fixture
    def db_with_data(self):
        """Create database with sample data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_ledger.db")
            conn = init_db(db_path)

            # Insert a reconcile run
            run_id = insert_reconcile_run(
                conn, "spd.csv", "his.csv",
                total_spd=50, total_his=80,
                total_anomalies=12, match_rate=71.0
            )

            # Insert some anomalies
            insert_anomaly(
                conn, run_id, "ANOM-0001", "LOT001", "注射器",
                spc_qty=100, his_qty=95,
                diff_type="QUANTITY_MISMATCH",
                diff_note="数量差异：SPD入库多于HIS计费",
                spc_in_date="2024-01-15",
                his_charge_date="2024-01-16"
            )

            insert_anomaly(
                conn, run_id, "ANOM-0002", "", "采血管",
                spc_qty=75, his_qty=0,
                diff_type="LOT_MISSING",
                diff_note="批号缺失",
                spc_in_date="2024-01-17"
            )

            yield conn, run_id
            close_db(conn)

    def test_init_db(self, db_conn):
        """Test database initialization."""
        cursor = db_conn.cursor()

        # Check reconcile_runs table exists
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name='reconcile_runs'
        """)
        assert cursor.fetchone() is not None

        # Check anomalies table exists
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name='anomalies'
        """)
        assert cursor.fetchone() is not None

    def test_insert_reconcile_run(self, db_conn):
        """Test inserting a reconcile run."""
        run_id = insert_reconcile_run(
            db_conn, "spd.csv", "his.csv",
            total_spd=50, total_his=80,
            total_anomalies=12, match_rate=71.5
        )

        assert run_id is not None
        assert run_id > 0

    def test_insert_anomaly(self, db_conn):
        """Test inserting an anomaly record."""
        run_id = insert_reconcile_run(
            db_conn, "spd.csv", "his.csv",
            total_spd=50, total_his=80,
            total_anomalies=1, match_rate=70.0
        )

        insert_anomaly(
            db_conn, run_id, "ANOM-TEST-001", "LOT001", "注射器",
            spc_qty=100, his_qty=95,
            diff_type="QUANTITY_MISMATCH",
            diff_note="测试异常"
        )

        cursor = db_conn.cursor()
        cursor.execute("SELECT * FROM anomalies WHERE anomaly_id = ?", ("ANOM-TEST-001",))
        row = cursor.fetchone()

        assert row is not None
        assert row[1] == run_id  # run_id
        assert row[2] == "LOT001"  # lot_number

    def test_query_anomalies_no_filter(self, db_with_data):
        """Test querying anomalies without filters."""
        conn, run_id = db_with_data

        anomalies = query_anomalies(conn)
        assert len(anomalies) == 2

    def test_query_anomalies_by_run_id(self, db_with_data):
        """Test querying anomalies by run ID."""
        conn, run_id = db_with_data

        anomalies = query_anomalies(conn, run_id=run_id)
        assert len(anomalies) == 2

    def test_query_anomalies_by_diff_type(self, db_with_data):
        """Test querying anomalies by diff type."""
        conn, run_id = db_with_data

        anomalies = query_anomalies(conn, diff_type="LOT_MISSING")
        assert len(anomalies) == 1
        assert anomalies[0]["lot_number"] == ""

    def test_query_reconcile_runs(self, db_with_data):
        """Test querying reconcile runs."""
        conn, run_id = db_with_data

        runs = query_reconcile_runs(conn)
        assert len(runs) == 1
        assert runs[0]["total_spd"] == 50

    def test_update_cosign_status(self, db_with_data):
        """Test updating cosign status."""
        conn, run_id = db_with_data

        result = update_cosign_status(conn, "ANOM-0001", "已会签")
        assert result is True

        anomalies = query_anomalies(conn, cosign_status="已会签")
        assert len(anomalies) == 1
        assert anomalies[0]["anomaly_id"] == "ANOM-0001"

    def test_update_cosign_status_not_found(self, db_with_data):
        """Test updating cosign status for non-existent anomaly."""
        conn, run_id = db_with_data

        result = update_cosign_status(conn, "NONEXISTENT", "已会签")
        assert result is False

    def test_export_ledger_csv(self, db_with_data):
        """Test exporting ledger to CSV."""
        conn, run_id = db_with_data

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = os.path.join(tmpdir, "export.csv")
            result_path = export_ledger_csv(conn, output_path=csv_path)

            assert os.path.exists(result_path)

            # Verify CSV content
            with open(result_path, 'r', encoding='utf-8-sig') as f:
                lines = f.readlines()
                assert len(lines) == 3  # Header + 2 data rows

    def test_reset_database(self):
        """Test database reset."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_reset.db")
            conn = init_db(db_path)

            # Insert some data
            run_id = insert_reconcile_run(
                conn, "spd.csv", "his.csv",
                total_spd=50, total_his=80,
                total_anomalies=5, match_rate=60.0
            )

            close_db(conn)

            # Reset the database
            reset_database(db_path)

            # Verify data is gone
            conn2 = sqlite3.connect(db_path)
            cursor = conn2.cursor()
            cursor.execute("SELECT COUNT(*) FROM reconcile_runs")
            count = cursor.fetchone()[0]
            conn2.close()

            assert count == 0

    def test_get_db_path_default(self):
        """Test default database path."""
        path = get_db_path()
        assert path.name == "ledger.db"

    def test_get_db_path_custom(self):
        """Test custom database path."""
        custom_path = Path("/custom/path/db.sqlite")
        path = get_db_path(str(custom_path))
        # On Windows, Path("C:/custom/path/db.sqlite").name is "db.sqlite"
        # and the parent would be "/custom/path"
        # get_db_path extracts name and creates ledger.db in parent
        assert path.name == "ledger.db"