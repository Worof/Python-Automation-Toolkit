import os

from autotoolkit.file_organizer import is_sensitive_file, load_configuration, organize
from autotoolkit.default_config import DEFAULT_EXTENSION_MAP


def test_is_sensitive_file():
    assert is_sensitive_file("id_rsa.pem")
    assert is_sensitive_file(".env")
    assert not is_sensitive_file("photo.jpg")


def test_load_configuration_missing_file_falls_back_to_default(tmp_path):
    config = load_configuration(str(tmp_path / "nope.json"))
    assert config == DEFAULT_EXTENSION_MAP


def test_organize_moves_files_by_type(tmp_path):
    (tmp_path / "photo.jpg").write_text("fake image")
    (tmp_path / "notes.txt").write_text("fake doc")
    (tmp_path / "unknown.xyz").write_text("no mapping")

    moves = organize(str(tmp_path), DEFAULT_EXTENSION_MAP, dry_run=False)

    assert (tmp_path / "Images" / "photo.jpg").exists()
    assert (tmp_path / "Documents" / "notes.txt").exists()
    assert (tmp_path / "unknown.xyz").exists()  # unmapped extension stays put
    assert len(moves) == 2


def test_organize_dry_run_does_not_move_files(tmp_path):
    (tmp_path / "photo.png").write_text("fake image")

    moves = organize(str(tmp_path), DEFAULT_EXTENSION_MAP, dry_run=True)

    assert (tmp_path / "photo.png").exists()
    assert not (tmp_path / "Images").exists()
    assert moves == []
