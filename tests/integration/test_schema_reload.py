"""
test_schema_reload.py
---------------------
Tujuan  : Menguji perubahan kolom antar load: kolom hilang jadi NULL, kolom baru ditambahkan.
Jenis   : integration (lewat load_partition penuh).
Catatan : Tes unit untuk prepare_table dan check_columns: tests/unit/test_schema_evolution.py.
"""
import pytest


def test_missing_column_becomes_null(env):
    env.write_csv("Oktober", env.rows)
    env.load()

    short_rows = [row.rsplit(",", 1)[0] for row in env.rows]  # buang kolom revenue
    env.write_csv("Oktober", short_rows, header="ad_id,date,impressions,spend,purchases")
    with pytest.raises(ValueError, match="revenue"):
        env.load()

    revenues = env.query("SELECT revenue FROM raw.meta_ads WHERE _period = '2024-10'")
    assert revenues and all(value is not None for (value,) in revenues)  # data lama utuh


def test_new_column_is_added_to_table(env):
    env.write_csv("Oktober", env.rows)
    env.load()

    rows_with_extra = [row + ",x" for row in env.rows]
    env.write_csv("Oktober", rows_with_extra, header=env.header + ",extra")
    result = env.load()

    sql = "SELECT column_name FROM information_schema.columns WHERE table_name = 'meta_ads'"
    columns = [row[0] for row in env.query(sql)]
    assert "extra" in columns
    assert any("extra" in warning for warning in result["warnings"])
