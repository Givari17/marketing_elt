"""
test_file_resolution.py
-----------------------
Tujuan  : Menguji resolve_file: memilih file CSV sumber di folder periode.
Jenis   : unit (hanya filesystem sementara, tanpa DuckDB).
"""
import pytest

from include.ingest.files import resolve_file


def make_file(data_dir, folder, name):
    """Buat file <data_dir>/<folder>/<name> (isinya tidak penting)."""
    folder_path = data_dir / folder
    folder_path.mkdir(exist_ok=True)
    file = folder_path / name
    file.write_text("x")
    return file


def test_finds_matching_csv(tmp_path):
    expected = make_file(tmp_path, "Oktober", "meta_ads_okt2024_flat.csv")

    assert resolve_file("meta_ads", "Oktober", tmp_path) == expected


def test_folder_name_is_case_insensitive(tmp_path):
    expected = make_file(tmp_path, "Oktober", "meta_ads_okt.csv")

    assert resolve_file("meta_ads", "oktober", tmp_path) == expected


def test_missing_folder_returns_none(tmp_path):
    assert resolve_file("meta_ads", "Oktober", tmp_path) is None


def test_no_matching_file_returns_none(tmp_path):
    make_file(tmp_path, "Oktober", "inventory_oct.csv")

    assert resolve_file("meta_ads", "Oktober", tmp_path) is None


def test_xlsx_is_ignored(tmp_path):
    make_file(tmp_path, "Oktober", "meta_ads_okt.xlsx")

    assert resolve_file("meta_ads", "Oktober", tmp_path) is None


def test_two_matching_files_raise_error(tmp_path):
    make_file(tmp_path, "Oktober", "meta_ads_a.csv")
    make_file(tmp_path, "Oktober", "meta_ads_b.csv")

    with pytest.raises(ValueError):
        resolve_file("meta_ads", "Oktober", tmp_path)
