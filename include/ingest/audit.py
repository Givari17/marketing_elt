"""
audit.py
--------
Tujuan  : Mencatat hasil setiap load (raw._load_audit) dan meringkas satu run.
Pemilik : tabel raw._load_audit.
"""
import json

import duckdb

from include.config import DUCKDB_PATH


def create_audit_table(con):
    """Buat raw._load_audit (aman dijalankan berulang)."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw._load_audit (
            run_id VARCHAR, source VARCHAR, period VARCHAR, status VARCHAR,
            row_count BIGINT, quarantined_rows BIGINT, file_name VARCHAR,
            warnings VARCHAR, loaded_at TIMESTAMP
        )
    """)
    # Untuk database lama yang dibuat sebelum fitur karantina
    con.execute("ALTER TABLE raw._load_audit ADD COLUMN IF NOT EXISTS quarantined_rows BIGINT")


def write_audit(con, run_id, result, file_name):
    warnings = result["warnings"]
    con.execute("""
        INSERT INTO raw._load_audit
            (run_id, source, period, status, row_count, quarantined_rows,
             file_name, warnings, loaded_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CAST(current_timestamp AS TIMESTAMP))
    """, [run_id, result["source"], result["period"], result["status"],
          result["row_count"], result["quarantined"], file_name,
          json.dumps(warnings, ensure_ascii=False) if warnings else None])


def summarize_run(run_id, db_path=DUCKDB_PATH):
    con = duckdb.connect(db_path, read_only=True)
    rows = con.execute(
        "SELECT source, period, status, row_count, quarantined_rows, warnings "
        "FROM raw._load_audit WHERE run_id = ? ORDER BY source, period", [run_id],
    ).fetchall()
    con.close()
    return rows
