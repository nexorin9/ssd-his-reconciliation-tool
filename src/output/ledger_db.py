"""SQLite ledger database module for anomaly persistence."""
import sqlite3
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime


def get_db_path(db_dir: Optional[str] = None) -> Path:
    """Get database file path.

    Args:
        db_dir: Directory for database file. If None, uses current directory.

    Returns:
        Path to ledger.db file.
    """
    if db_dir is None:
        db_dir = "."
    return Path(db_dir) / "ledger.db"


def init_db(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Initialize the SQLite database with required tables.

    Creates the ledger.db file and sets up:
    - anomalies table: stores detected reconciliation anomalies
    - reconcile_runs table: stores reconciliation run metadata

    Args:
        db_path: Path to database file. If None, creates 'ledger.db' in current directory.

    Returns:
        sqlite3.Connection object to the initialized database.
    """
    if db_path is None:
        db_path = get_db_path()
    else:
        db_path = Path(db_path)

    # Create parent directory if it doesn't exist
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # Create reconcile_runs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reconcile_runs (
            run_id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_date TEXT NOT NULL,
            spd_file TEXT,
            his_file TEXT,
            total_spd INTEGER DEFAULT 0,
            total_his INTEGER DEFAULT 0,
            total_anomalies INTEGER DEFAULT 0,
            match_rate REAL DEFAULT 0.0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create anomalies table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS anomalies (
            anomaly_id TEXT PRIMARY KEY,
            run_id INTEGER,
            lot_number TEXT,
            item_name TEXT,
            spc_qty INTEGER,
            his_qty INTEGER,
            diff_type TEXT,
            diff_note TEXT,
            spc_in_date TEXT,
            his_charge_date TEXT,
            cosign_status TEXT DEFAULT '待会签',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES reconcile_runs(run_id)
        )
    """)

    # Create indexes for common queries
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_anomalies_run_id
        ON anomalies(run_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_anomalies_diff_type
        ON anomalies(diff_type)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_anomalies_cosign_status
        ON anomalies(cosign_status)
    """)

    conn.commit()
    return conn


def close_db(conn: sqlite3.Connection) -> None:
    """Close database connection.

    Args:
        conn: sqlite3.Connection to close.
    """
    if conn:
        conn.close()


def insert_reconcile_run(conn: sqlite3.Connection, spd_file: str, his_file: str,
                         total_spd: int, total_his: int, total_anomalies: int,
                         match_rate: float) -> int:
    """Insert a new reconcile run record.

    Args:
        conn: Database connection.
        spd_file: Path to SPD CSV file.
        his_file: Path to HIS CSV file.
        total_spd: Total SPD records processed.
        total_his: Total HIS records processed.
        total_anomalies: Total anomalies detected.
        match_rate: Match rate percentage.

    Returns:
        run_id of the inserted record.
    """
    cursor = conn.cursor()
    run_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        INSERT INTO reconcile_runs
        (run_date, spd_file, his_file, total_spd, total_his, total_anomalies, match_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (run_date, spd_file, his_file, total_spd, total_his, total_anomalies, match_rate))

    conn.commit()
    return cursor.lastrowid


def insert_anomaly(conn: sqlite3.Connection, run_id: int, anomaly_id: str,
                   lot_number: str, item_name: str, spc_qty: int, his_qty: int,
                   diff_type: str, diff_note: str,
                   spc_in_date: Optional[str] = None,
                   his_charge_date: Optional[str] = None,
                   cosign_status: str = "待会签") -> None:
    """Insert an anomaly record.

    Args:
        conn: Database connection.
        run_id: ID of the reconcile run this anomaly belongs to.
        anomaly_id: Unique anomaly identifier.
        lot_number: Lot number from SPD record.
        item_name: Item name.
        spc_qty: SPD quantity.
        his_qty: HIS quantity.
        diff_type: Type of difference (LOT_MISSING, QUANTITY_MISMATCH, etc).
        diff_note: Human-readable difference note.
        spc_in_date: SPD in-date as string (YYYY-MM-DD).
        his_charge_date: HIS charge date as string (YYYY-MM-DD).
        cosign_status: Cosign status (待会签/已会签).
    """
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO anomalies
        (run_id, anomaly_id, lot_number, item_name, spc_qty, his_qty,
         diff_type, diff_note, spc_in_date, his_charge_date, cosign_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (run_id, anomaly_id, lot_number, item_name, spc_qty, his_qty,
          diff_type, diff_note, spc_in_date, his_charge_date, cosign_status))

    conn.commit()


def query_anomalies(conn: sqlite3.Connection, run_id: Optional[int] = None,
                    diff_type: Optional[str] = None,
                    cosign_status: Optional[str] = None) -> List[Dict[str, Any]]:
    """Query anomalies with optional filters.

    Args:
        conn: Database connection.
        run_id: Filter by run ID.
        diff_type: Filter by difference type.
        cosign_status: Filter by cosign status.

    Returns:
        List of anomaly records as dictionaries.
    """
    cursor = conn.cursor()

    query = "SELECT * FROM anomalies WHERE 1=1"
    params = []

    if run_id is not None:
        query += " AND run_id = ?"
        params.append(run_id)

    if diff_type is not None:
        query += " AND diff_type = ?"
        params.append(diff_type)

    if cosign_status is not None:
        query += " AND cosign_status = ?"
        params.append(cosign_status)

    query += " ORDER BY created_at DESC"

    cursor.execute(query, params)
    rows = cursor.fetchall()

    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in rows]


def query_reconcile_runs(conn: sqlite3.Connection,
                         limit: int = 10) -> List[Dict[str, Any]]:
    """Query recent reconcile runs.

    Args:
        conn: Database connection.
        limit: Maximum number of runs to return.

    Returns:
        List of reconcile run records as dictionaries.
    """
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM reconcile_runs
        ORDER BY created_at DESC
        LIMIT ?
    """, (limit,))

    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in rows]


def update_cosign_status(conn: sqlite3.Connection, anomaly_id: str,
                         new_status: str) -> bool:
    """Update cosign status for an anomaly.

    Args:
        conn: Database connection.
        anomaly_id: ID of the anomaly to update.
        new_status: New cosign status.

    Returns:
        True if update succeeded, False otherwise.
    """
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE anomalies
        SET cosign_status = ?
        WHERE anomaly_id = ?
    """, (new_status, anomaly_id))

    conn.commit()
    return cursor.rowcount > 0


def export_ledger_csv(conn: sqlite3.Connection, run_id: Optional[int] = None,
                      output_path: Optional[str] = None) -> str:
    """Export ledger to CSV file.

    Args:
        conn: Database connection.
        run_id: Specific run ID to export. If None, exports all.
        output_path: Path for output CSV. If None, uses 'ledger_export.csv'.

    Returns:
        Path to the exported CSV file.
    """
    import csv

    if output_path is None:
        output_path = "ledger_export.csv"

    cursor = conn.cursor()

    if run_id is not None:
        cursor.execute("""
            SELECT a.*, r.run_date
            FROM anomalies a
            JOIN reconcile_runs r ON a.run_id = r.run_id
            WHERE a.run_id = ?
            ORDER BY a.created_at DESC
        """, (run_id,))
    else:
        cursor.execute("""
            SELECT a.*, r.run_date
            FROM anomalies a
            JOIN reconcile_runs r ON a.run_id = r.run_id
            ORDER BY a.created_at DESC
        """)

    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]

    with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(zip(columns, row)))

    return output_path


def reset_database(db_path: Optional[str] = None) -> None:
    """Reset (drop and recreate) the database.

    WARNING: This will delete all existing data.

    Args:
        db_path: Path to database file.
    """
    if db_path is None:
        db_path = get_db_path()
    else:
        db_path = Path(db_path)

    if db_path.exists():
        os.remove(db_path)

    init_db(str(db_path))