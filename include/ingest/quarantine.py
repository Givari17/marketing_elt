"""
quarantine.py
-------------
Tujuan  : Menyimpan baris CSV yang rusak (raw._quarantine) agar tidak mencemari tabel raw.
Pemilik : tabel raw._quarantine.
Catatan : Spesifik DuckDB: replace_quarantine membaca REJECT_TABLE (hasil store_rejects).
          Ini salah satu titik yang diganti saat pindah ke Snowflake.
"""
from include.ingest.common import REJECT_TABLE


def create_quarantine_table(con):
    """Buat raw._quarantine (aman dijalankan berulang)."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw._quarantine (
            run_id VARCHAR, source VARCHAR, period VARCHAR, file_name VARCHAR,
            line_number BIGINT, column_name VARCHAR, error_type VARCHAR,
            error_message VARCHAR, csv_line VARCHAR, quarantined_at TIMESTAMP
        )
    """)


def temp_table_exists(con, name):
    sql = "SELECT count(*) FROM duckdb_tables() WHERE table_name = ?"
    return con.execute(sql, [name]).fetchone()[0] > 0


def clear_quarantine(con, source, period):
    sql = "DELETE FROM raw._quarantine WHERE source = ? AND period = ?"
    con.execute(sql, [source, period])


def replace_quarantine(con, run_id, source, period, file_name):
    """Ganti isi karantina partisi ini. Return jumlah baris yang dikarantina.

    Butuh: REJECT_TABLE (hanya ada jika CSV sudah dibaca lewat read_csv_to_temp).
    """
    clear_quarantine(con, source, period)
    if not temp_table_exists(con, REJECT_TABLE):
        return 0
    con.execute(f"""
        INSERT INTO raw._quarantine
        SELECT ?::VARCHAR, ?::VARCHAR, ?::VARCHAR, ?::VARCHAR,
               line, column_name, error_type::VARCHAR, error_message, csv_line,
               CAST(current_timestamp AS TIMESTAMP)
        FROM {REJECT_TABLE}
    """, [run_id, source, period, file_name])
    count_sql = f"SELECT count(DISTINCT line) FROM {REJECT_TABLE}"
    return con.execute(count_sql).fetchone()[0]
