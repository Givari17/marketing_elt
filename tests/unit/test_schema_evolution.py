"""
test_schema_evolution.py
------------------------
Tujuan  : Menguji prepare_table (buat tabel / tambah kolom) dan check_columns (peringatan).
Jenis   : unit (DuckDB di memori, tanpa file).
"""
import duckdb
import pytest

from include import loaders
from include.config import SOURCES


@pytest.fixture
def con():
    connection = duckdb.connect()
    connection.execute("CREATE SCHEMA raw")
    yield connection
    connection.close()


def make_stg(con, columns):
    """Buat tabel sementara _stg: kolom data + kolom metadata (seperti hasil staging)."""
    all_columns = columns + loaders.META_COLS
    definition = ", ".join(f'"{name}" VARCHAR' for name in all_columns)
    con.execute(f"CREATE OR REPLACE TEMP TABLE _stg ({definition})")


def test_prepare_table_creates_table_when_missing(con):
    make_stg(con, ["ad_id", "spend"])

    warnings = loaders.prepare_table(con, "meta_ads", ["ad_id", "spend"])

    assert warnings == []
    assert "spend" in loaders.table_columns(con, "meta_ads")


def test_prepare_table_adds_new_column(con):
    make_stg(con, ["ad_id"])
    loaders.prepare_table(con, "meta_ads", ["ad_id"])

    warnings = loaders.prepare_table(con, "meta_ads", ["ad_id", "extra"])

    assert "extra" in loaders.table_columns(con, "meta_ads")
    assert any("extra" in warning for warning in warnings)


def test_check_columns_warns_about_missing_column(con):
    make_stg(con, ["ad_id", "revenue"])
    loaders.prepare_table(con, "meta_ads", ["ad_id", "revenue"])

    warnings = loaders.check_columns(con, "meta_ads", ["ad_id"])

    assert any("revenue" in warning for warning in warnings)


def test_check_columns_has_no_warning_when_complete(con):
    required = SOURCES["meta_ads"]["required_columns"]
    make_stg(con, required)
    loaders.prepare_table(con, "meta_ads", required)

    assert loaders.check_columns(con, "meta_ads", required) == []
