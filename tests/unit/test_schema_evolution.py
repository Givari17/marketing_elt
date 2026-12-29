"""
test_schema_evolution.py
------------------------
Tujuan  : Menguji prepare_table (buat tabel / tambah kolom) dan check_columns (peringatan).
Jenis   : unit (DuckDB di memori, tanpa file).
"""
import duckdb
import pytest

from include.config import SOURCES
from include.ingest import schema
from include.ingest.common import META_COLS, STAGING_VIEW


@pytest.fixture
def con():
    connection = duckdb.connect()
    connection.execute("CREATE SCHEMA raw")
    yield connection
    connection.close()


def make_stg(con, columns):
    """Buat STAGING_VIEW: kolom data + kolom metadata (seperti hasil staging)."""
    all_columns = columns + META_COLS
    definition = ", ".join(f'"{name}" VARCHAR' for name in all_columns)
    con.execute(f"CREATE OR REPLACE TEMP TABLE {STAGING_VIEW} ({definition})")


def test_prepare_table_creates_table_when_missing(con):
    make_stg(con, ["ad_id", "spend"])

    warnings = schema.prepare_table(con, "meta_ads", ["ad_id", "spend"])

    assert warnings == []
    assert "spend" in schema.table_columns(con, "meta_ads")


def test_prepare_table_adds_new_column(con):
    make_stg(con, ["ad_id"])
    schema.prepare_table(con, "meta_ads", ["ad_id"])

    warnings = schema.prepare_table(con, "meta_ads", ["ad_id", "extra"])

    assert "extra" in schema.table_columns(con, "meta_ads")
    assert any("extra" in warning for warning in warnings)


def test_check_columns_warns_about_missing_column(con):
    required = SOURCES["meta_ads"]["required_columns"]
    make_stg(con, required + ["hook"])
    schema.prepare_table(con, "meta_ads", required + ["hook"])

    warnings = schema.check_columns(con, "meta_ads", required)

    assert any("hook" in warning for warning in warnings)


def test_check_columns_has_no_warning_when_complete(con):
    required = SOURCES["meta_ads"]["required_columns"]
    make_stg(con, required)
    schema.prepare_table(con, "meta_ads", required)

    assert schema.check_columns(con, "meta_ads", required) == []
