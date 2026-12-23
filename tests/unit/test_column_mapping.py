"""
test_column_mapping.py
----------------------
Tujuan  : Menguji pemetaan nama kolom CSV -> nama kolom tabel raw.
Jenis   : unit (fungsi murni, atau DuckDB di memori).
"""
import duckdb
import pytest

from include.ingest.common import CSV_TABLE
from include.ingest.reader import column_mapping, normalize_column


@pytest.fixture
def con():
    connection = duckdb.connect()
    yield connection
    connection.close()


def make_csv_table(con, columns):
    """Buat CSV_TABLE dengan nama kolom seperti hasil baca CSV."""
    definition = ", ".join(f'"{name}" VARCHAR' for name in columns)
    con.execute(f"CREATE TEMP TABLE {CSV_TABLE} ({definition})")


@pytest.mark.parametrize("name, expected", [
    ("Kota/Kabupaten", "kota_kabupaten"),
    ("ctr(hypothetical)", "ctr_hypothetical"),
    ("  Total Diskon ", "total_diskon"),
    ("", "col_3"),
    ("7days", "c_7days"),
])
def test_normalize_column(name, expected):
    assert normalize_column(name, 3) == expected


def test_column_mapping_renames_columns(con):
    make_csv_table(con, ["Kota/Kabupaten", "ctr(hypothetical)"])

    mapping = column_mapping(con)

    assert mapping == [
        ("Kota/Kabupaten", "kota_kabupaten"),
        ("ctr(hypothetical)", "ctr_hypothetical"),
    ]


def test_column_mapping_deduplicates_names(con):
    make_csv_table(con, ["Total Diskon", "total_diskon"])

    new_names = [new for _, new in column_mapping(con)]

    assert new_names == ["total_diskon", "total_diskon_dup"]
