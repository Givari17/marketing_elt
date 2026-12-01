"""
snapshot.py
-----------
Tujuan  : Menyimpan sidik jari isi raw layer (jumlah baris + checksum per partisi).
Input   : nama snapshot, misalnya "run1".
Output  : idempotency/snapshots/<nama>.json
Cara    : python idempotency/snapshot.py run1
Catatan : - Jalankan hanya saat DAG tidak berjalan (DuckDB hanya boleh satu writer).
          - Kolom _loaded_at tidak dihitung karena nilainya selalu berubah.
"""
import json
import sys
from pathlib import Path

import duckdb

# --- Konfigurasi ---
HERE = Path(__file__).resolve().parent
DB_PATH = HERE.parent / "warehouse" / "marketing.duckdb"
OUT_DIR = HERE / "snapshots"


def list_raw_tables(con):
    rows = con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw'"
    ).fetchall()
    names = [row[0] for row in rows]
    # Tabel berawalan "_" adalah tabel sistem (audit, quarantine)
    return [name for name in names if not name.startswith("_")]


def snapshot_table(con, table):
    sql = f"""
        SELECT _period, count(*), md5(string_agg(_row_hash, '' ORDER BY _row_hash))
        FROM raw.{table}
        GROUP BY _period
    """
    result = {}
    for period, rows, checksum in con.execute(sql).fetchall():
        result[f"{table}|{period}"] = {"rows": rows, "checksum": checksum}
    return result


def snapshot_quarantine(con):
    sql = "SELECT source, period, count(*) FROM raw._quarantine GROUP BY source, period"
    result = {}
    for source, period, rows in con.execute(sql).fetchall():
        result[f"_quarantine:{source}|{period}"] = {"rows": rows}
    return result


def main():
    if len(sys.argv) != 2:
        sys.exit("Cara pakai: python idempotency/snapshot.py <nama>")
    name = sys.argv[1]

    con = duckdb.connect(str(DB_PATH), read_only=True)
    result = {}
    for table in list_raw_tables(con):
        result.update(snapshot_table(con, table))
    result.update(snapshot_quarantine(con))
    con.close()

    if not result:
        sys.exit("Snapshot kosong: jalankan DAG sampai selesai dulu.")

    OUT_DIR.mkdir(exist_ok=True)
    out_file = OUT_DIR / f"{name}.json"
    out_file.write_text(json.dumps(result, indent=2, sort_keys=True))
    print(f"Tersimpan: {out_file} ({len(result)} entri)")


if __name__ == "__main__":
    main()
