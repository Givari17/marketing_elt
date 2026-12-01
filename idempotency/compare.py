"""
compare.py
----------
Tujuan  : Membandingkan dua snapshot untuk membuktikan idempotensi.
Input   : nama snapshot sebelum dan sesudah load ulang.
Output  : PASS jika identik; FAIL + daftar perbedaan jika tidak (exit code 1).
Cara    : python idempotency/compare.py run1 run2
"""
import json
import sys
from pathlib import Path

# --- Konfigurasi ---
SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"


def load_snapshot(name):
    path = SNAPSHOT_DIR / f"{name}.json"
    return json.loads(path.read_text())


def find_differences(before, after):
    differences = []
    for key in sorted(before.keys() | after.keys()):
        if before.get(key) != after.get(key):
            differences.append((key, before.get(key), after.get(key)))
    return differences


def main():
    if len(sys.argv) != 3:
        sys.exit("Cara pakai: python idempotency/compare.py <sebelum> <sesudah>")

    before = load_snapshot(sys.argv[1])
    after = load_snapshot(sys.argv[2])
    differences = find_differences(before, after)

    if not differences:
        print(f"PASS: {len(before)} entri identik")
        return

    print(f"FAIL: {len(differences)} entri berbeda")
    for key, old, new in differences:
        print(f"  {key}")
        print(f"    sebelum: {old}")
        print(f"    sesudah: {new}")
    sys.exit(1)


if __name__ == "__main__":
    main()
