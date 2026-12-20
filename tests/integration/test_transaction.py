"""
test_transaction.py
-------------------
Tujuan  : Membuktikan load bersifat atomik (error di tengah jalan = ROLLBACK) dan
          setiap kegagalan tercatat FAILED di audit.
Jenis   : integration (file DuckDB + CSV sementara).
"""
import pytest

from include import loaders


def force_error_after_partition_replaced(monkeypatch):
    """Langkah karantina dibuat gagal, setelah partisi sudah diganti dalam transaksi."""
    def broken(*args, **kwargs):
        raise RuntimeError("error buatan untuk tes")

    monkeypatch.setattr(loaders, "replace_quarantine", broken)


def test_error_rolls_back_partition(env, monkeypatch):
    env.write_csv("Oktober", env.rows)
    env.load()
    before = env.fingerprint("2025-10")

    env.write_csv("Oktober", env.rows + ["A9,2025-10-09,900,1.0,1,10.0"])
    force_error_after_partition_replaced(monkeypatch)
    with pytest.raises(RuntimeError):
        env.load()

    assert env.fingerprint("2025-10") == before


def test_error_is_recorded_as_failed_in_audit(env, monkeypatch):
    env.write_csv("Oktober", env.rows)
    force_error_after_partition_replaced(monkeypatch)

    with pytest.raises(RuntimeError):
        env.load()

    status, warnings = env.query("SELECT status, warnings FROM raw._load_audit")[0]
    assert status == "FAILED"
    assert "error buatan" in warnings


def test_two_matching_files_are_recorded_as_failed(env):
    env.write_csv("Oktober", env.rows)
    (env.data_dir / "Oktober" / "meta_ads_copy.csv").write_text("x")

    with pytest.raises(ValueError):
        env.load()

    status = env.query("SELECT status FROM raw._load_audit")[0][0]
    assert status == "FAILED"
