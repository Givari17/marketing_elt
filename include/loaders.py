"""
loaders.py
----------
Tujuan  : Memuat satu partisi (source, period) dari CSV ke DuckDB schema raw.
Alur    : cari file -> baca CSV -> sesuaikan schema -> ganti partisi -> catat audit.
Prinsip : 1. Idempotent : partisi lama dihapus lalu diisi ulang dalam SATU transaksi.
          2. Raw apa adanya : semua kolom VARCHAR, tanpa imputasi atau casting.
          3. Baris rusak (struktur CSV) tidak dimuat, disimpan di raw._quarantine.
Catatan : - Kolom hilang diisi NULL, kolom baru ditambahkan ke tabel.
          - File hilang: data lama dibiarkan. File kosong: partisi dikosongkan.
"""
import json
import os

import duckdb

from include.config import (DATA_DIR, DUCKDB_PATH, SOURCES, normalize_column,
                            resolve_file)

META_COLS = ["_source_file", "_period", "_loaded_at", "_row_hash"]

STATUS_SUCCESS = "SUCCESS"
STATUS_EMPTY = "EMPTY"
STATUS_MISSING = "MISSING_FILE"
STATUS_FAILED = "FAILED"

# Objek sementara per load (hilang saat koneksi ditutup):
#   nama          dibuat oleh              dipakai oleh
#   CSV_TABLE     read_csv_to_temp         column_mapping, create_staging_view
#   STAGING_VIEW  create_staging_view      prepare_table, replace_partition, load_file
#   REJECT_TABLE  DuckDB (store_rejects)   replace_quarantine
CSV_TABLE = "_csv"
STAGING_VIEW = "_stg"
REJECT_TABLE = "reject_errors"


# ---------------------------------------------------------------- helper kecil
def quote_name(name):
    return '"' + name.replace('"', '""') + '"'


def quote_text(text):
    return "'" + text.replace("'", "''") + "'"


def table_columns(con, source):
    """Kolom tabel raw.<source>; None jika tabel belum ada."""
    rows = con.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'raw' AND table_name = ? ORDER BY ordinal_position",
        [source],
    ).fetchall()
    return [row[0] for row in rows] or None


def temp_table_exists(con, name):
    sql = "SELECT count(*) FROM duckdb_tables() WHERE table_name = ?"
    return con.execute(sql, [name]).fetchone()[0] > 0


def make_result(source, period, status, rows=0, quarantined=0, warnings=None):
    return {"source": source, "period": period, "status": status,
            "row_count": rows, "quarantined": quarantined, "warnings": warnings or []}


# ---------------------------------------------------------------- warehouse
def init_warehouse(db_path=DUCKDB_PATH):
    """Buat schema raw, tabel audit, dan tabel karantina (aman dijalankan berulang)."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    con = duckdb.connect(db_path)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw._load_audit (
            run_id VARCHAR, source VARCHAR, period VARCHAR, status VARCHAR,
            row_count BIGINT, quarantined_rows BIGINT, file_name VARCHAR,
            warnings VARCHAR, loaded_at TIMESTAMP
        )
    """)
    # Untuk database lama yang dibuat sebelum fitur karantina
    con.execute("ALTER TABLE raw._load_audit ADD COLUMN IF NOT EXISTS quarantined_rows BIGINT")
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw._quarantine (
            run_id VARCHAR, source VARCHAR, period VARCHAR, file_name VARCHAR,
            line_number BIGINT, column_name VARCHAR, error_type VARCHAR,
            error_message VARCHAR, csv_line VARCHAR, quarantined_at TIMESTAMP
        )
    """)
    con.close()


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


# ---------------------------------------------------------------- langkah load
def read_csv_to_temp(con, path):
    """Baca CSV sekali. Membuat: CSV_TABLE (baris sehat) dan REJECT_TABLE (baris rusak)."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE {CSV_TABLE} AS
        SELECT * FROM read_csv({quote_text(str(path))},
            all_varchar=true, header=true, null_padding=false,
            sample_size=-1, store_rejects=true)
    """)


def column_mapping(con):
    """Pasangan (nama asli, nama baru) untuk tiap kolom. Butuh: CSV_TABLE."""
    rows = con.execute(f"DESCRIBE {CSV_TABLE}").fetchall()
    originals = [row[0] for row in rows]
    mapping, used = [], set()
    for index, original in enumerate(originals):
        new = normalize_column(original, index)
        while new in used:
            new += "_dup"
        used.add(new)
        mapping.append((original, new))
    return mapping


def create_staging_view(con, mapping, file_name, period):
    """Buat STAGING_VIEW: kolom bernama baru + 4 kolom metadata. Butuh: CSV_TABLE."""
    renamed = ", ".join(f"{quote_name(old)} AS {quote_name(new)}" for old, new in mapping)
    originals = ", ".join(quote_name(old) for old, _ in mapping)
    con.execute(f"""
        CREATE OR REPLACE TEMP VIEW {STAGING_VIEW} AS
        SELECT {renamed},
               {quote_text(file_name)} AS _source_file,
               {quote_text(period)} AS _period,
               CAST(current_timestamp AS TIMESTAMP) AS _loaded_at,
               md5(CAST(list_value({originals}) AS VARCHAR)) AS _row_hash
        FROM {CSV_TABLE}
    """)


def prepare_table(con, source, new_columns):
    """Buat tabel raw bila belum ada; tambah kolom baru. Return daftar warning.

    Butuh: STAGING_VIEW (bentuk tabel baru mengikuti view ini).
    """
    warnings = []
    existing = table_columns(con, source)
    if existing is None:
        sql = f"CREATE TABLE raw.{source} AS SELECT * FROM {STAGING_VIEW} WHERE false"
        con.execute(sql)
        return warnings
    for column in new_columns:
        if column not in existing:
            con.execute(f"ALTER TABLE raw.{source} ADD COLUMN {quote_name(column)} VARCHAR")
            warnings.append(f"kolom baru ditambahkan ke tabel: {column}")
    return warnings


def check_columns(con, source, new_columns):
    """Kolom hilang tidak menghentikan load (diisi NULL), hanya dicatat sebagai warning."""
    warnings = []
    table_cols = [c for c in table_columns(con, source) if c not in META_COLS]
    missing = [c for c in table_cols if c not in new_columns]
    if missing:
        warnings.append(f"kolom hilang di file (diisi NULL): {missing}")
    required = SOURCES[source]["required_columns"]
    required_missing = [c for c in required if c not in new_columns]
    if required_missing:
        warnings.append(f"kolom WAJIB hilang: {required_missing}")
    return warnings


def replace_partition(con, source, period, new_columns):
    """Inti idempotensi: hapus partisi lama, isi ulang dari STAGING_VIEW."""
    columns = ", ".join(quote_name(c) for c in new_columns + META_COLS)
    con.execute(f"DELETE FROM raw.{source} WHERE _period = ?", [period])
    insert_sql = (f"INSERT INTO raw.{source} ({columns}) "
                  f"SELECT {columns} FROM {STAGING_VIEW}")
    con.execute(insert_sql)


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


# ---------------------------------------------------------------- alur per kasus
def load_empty_file(con, run_id, source, period, file_name):
    """File 0 byte: partisi dikosongkan."""
    if table_columns(con, source):
        con.execute(f"DELETE FROM raw.{source} WHERE _period = ?", [period])
    clear_quarantine(con, source, period)
    result = make_result(source, period, STATUS_EMPTY, warnings=["file 0 byte"])
    write_audit(con, run_id, result, file_name)
    return result


def load_file(con, run_id, source, period, path):
    """Muat isi file. Dipanggil di dalam transaksi.

    Urutan langkah wajib: objek sementara dari langkah 1 dipakai langkah 2 dan 3.
    """
    if path.stat().st_size == 0:
        return load_empty_file(con, run_id, source, period, path.name)

    # 1. Baca dan siapkan data
    read_csv_to_temp(con, path)
    mapping = column_mapping(con)
    new_columns = [new for _, new in mapping]
    create_staging_view(con, mapping, path.name, period)
    row_count = con.execute(f"SELECT count(*) FROM {STAGING_VIEW}").fetchone()[0]

    # 2. Sesuaikan schema, lalu ganti partisi
    warnings = prepare_table(con, source, new_columns)
    warnings += check_columns(con, source, new_columns)
    replace_partition(con, source, period, new_columns)

    # 3. Karantina dan audit
    quarantined = replace_quarantine(con, run_id, source, period, path.name)
    if quarantined:
        warnings.append(f"{quarantined} baris dikarantina (lihat raw._quarantine)")
    status = STATUS_SUCCESS if row_count > 0 else STATUS_EMPTY
    if row_count == 0:
        warnings.append("tidak ada baris yang dimuat")
    result = make_result(source, period, status, row_count, quarantined, warnings)
    write_audit(con, run_id, result, path.name)
    return result


# ---------------------------------------------------------------- titik masuk
def load_partition(source, period, folder, run_id, db_path=DUCKDB_PATH, data_dir=DATA_DIR):
    """Muat satu partisi. Return dict hasil (status, row_count, quarantined, warnings)."""
    con = duckdb.connect(db_path)
    path = None
    try:
        path = resolve_file(source, folder, data_dir)
        # File tidak ada: catat saja, data lama dibiarkan
        if path is None:
            warning = f"file tidak ditemukan di folder '{folder}'"
            result = make_result(source, period, STATUS_MISSING, warnings=[warning])
            write_audit(con, run_id, result, None)
            return result

        con.execute("BEGIN TRANSACTION")
        try:
            result = load_file(con, run_id, source, period, path)
            con.execute("COMMIT")
            return result
        except Exception:
            con.execute("ROLLBACK")
            raise
    except Exception as error:
        # Catat kegagalan (di luar transaksi yang sudah dibatalkan), lalu lempar ulang
        file_name = path.name if path else None
        failed = make_result(source, period, STATUS_FAILED,
                             warnings=[f"{type(error).__name__}: {error}"])
        write_audit(con, run_id, failed, file_name)
        raise
    finally:
        con.close()


def summarize_run(run_id, db_path=DUCKDB_PATH):
    con = duckdb.connect(db_path, read_only=True)
    rows = con.execute(
        "SELECT source, period, status, row_count, quarantined_rows, warnings "
        "FROM raw._load_audit WHERE run_id = ? ORDER BY source, period", [run_id],
    ).fetchall()
    con.close()
    return rows
