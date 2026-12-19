"""
test_idempotency.py
-------------------
Tujuan  : Membuktikan load ulang tidak mengubah hasil, dan perubahan satu partisi
          tidak menyentuh partisi lain.
Jenis   : integration (file DuckDB + CSV sementara).
"""


def test_reload_gives_same_result(env):
    env.write_csv("Oktober", env.rows)
    env.load()
    first = env.fingerprint("2025-10")

    env.load()

    assert env.fingerprint("2025-10") == first


def test_changed_file_only_changes_own_partition(env):
    env.write_csv("Oktober", env.rows)
    env.write_csv("November", env.rows)
    env.load()
    env.load(folder="November", period="2025-11")
    november_before = env.fingerprint("2025-11")

    env.write_csv("Oktober", env.rows + ["A9,2025-10-09,900,1.0,1,10.0"])
    env.load()

    assert env.fingerprint("2025-10")[0] == 4
    assert env.fingerprint("2025-11") == november_before
