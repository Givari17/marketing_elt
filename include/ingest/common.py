"""
common.py
---------
Tujuan  : Konstanta dan helper kecil yang dipakai semua modul ingest.
Isi     : kolom metadata, status hasil load, nama objek sementara, quote_*, make_result.
Catatan : Modul ini tidak mengimpor modul lain, jadi aman diimpor dari mana saja.
"""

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


def quote_name(name):
    return '"' + name.replace('"', '""') + '"'


def quote_text(text):
    return "'" + text.replace("'", "''") + "'"


def make_result(source, period, status, rows=0, quarantined=0, warnings=None):
    return {"source": source, "period": period, "status": status,
            "row_count": rows, "quarantined": quarantined, "warnings": warnings or []}
