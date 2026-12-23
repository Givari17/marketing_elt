"""
loaders.py
----------
Tujuan  : Memuat satu partisi (source, period) dari CSV ke DuckDB schema raw.
Peran   : Pengatur alur dan transaksi. Langkah-langkahnya ada di paket include/ingest/.
Alur    : cari file -> baca CSV -> sesuaikan schema -> ganti partisi -> karantina -> audit.
Prinsip : 1. Idempotent : partisi lama dihapus lalu diisi ulang dalam SATU transaksi.
          2. Raw apa adanya : semua kolom VARCHAR, tanpa imputasi atau casting.
          3. Baris rusak (struktur CSV) tidak dimuat, disimpan di raw._quarantine.
Modul   : ingest/common (konstanta) | audit | files | quarantine | reader | schema
Catatan : - File hilang: data lama dibiarkan. File kosong: partisi dikosongkan.
          - Nama dari modul ingest diimpor ke sini, jadi DAG dan tes tetap memakai
            loaders.<nama> (misalnya loaders.summarize_run).
"""
import os

import duckdb

from include.config import DATA_DIR, DUCKDB_PATH
from include.ingest.audit import create_audit_table, summarize_run, write_audit
from include.ingest.common import (META_COLS, STAGING_VIEW, STATUS_EMPTY, STATUS_FAILED,
                                   STATUS_MISSING, STATUS_SUCCESS, make_result, quote_name)
from include.ingest.files import resolve_file
from include.ingest.quarantine import (clear_quarantine, create_quarantine_table,
                                       replace_quarantine)
from include.ingest.reader import column_mapping, create_staging_view, read_csv_to_temp
from include.ingest.schema import check_columns, prepare_table, table_columns


# ---------------------------------------------------------------- warehouse
def init_warehouse(db_path=DUCKDB_PATH):
    """Buat schema raw, tabel audit, dan tabel karantina (aman dijalankan berulang)."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    con = duckdb.connect(db_path)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    create_audit_table(con)
    create_quarantine_table(con)
    con.close()


# ---------------------------------------------------------------- ganti partisi
def replace_partition(con, source, period, new_columns):
    """Inti idempotensi: hapus partisi lama, isi ulang dari STAGING_VIEW."""
    columns = ", ".join(quote_name(c) for c in new_columns + META_COLS)
    con.execute(f"DELETE FROM raw.{source} WHERE _period = ?", [period])
    insert_sql = (f"INSERT INTO raw.{source} ({columns}) "
                  f"SELECT {columns} FROM {STAGING_VIEW}")
    con.execute(insert_sql)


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
