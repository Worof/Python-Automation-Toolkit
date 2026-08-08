from autotoolkit.duplicate_finder import find_duplicates, remove_duplicates


def test_find_duplicates_groups_identical_content(tmp_path):
    (tmp_path / "a.txt").write_text("same content")
    (tmp_path / "b.txt").write_text("same content")
    (tmp_path / "c.txt").write_text("different content")

    duplicates = find_duplicates(str(tmp_path))

    assert len(duplicates) == 1
    group = list(duplicates.values())[0]
    assert set(os_basenames(group)) == {"a.txt", "b.txt"}


def test_find_duplicates_ignores_same_size_different_content(tmp_path):
    (tmp_path / "a.txt").write_text("abc")
    (tmp_path / "b.txt").write_text("xyz")

    duplicates = find_duplicates(str(tmp_path))

    assert duplicates == {}


def test_remove_duplicates_dry_run_keeps_all_files(tmp_path):
    (tmp_path / "a.txt").write_text("same")
    (tmp_path / "b.txt").write_text("same")
    duplicates = find_duplicates(str(tmp_path))

    removed = remove_duplicates(duplicates, dry_run=True)

    assert (tmp_path / "a.txt").exists()
    assert (tmp_path / "b.txt").exists()
    assert len(removed) == 1


def test_remove_duplicates_keeps_one_copy(tmp_path):
    (tmp_path / "a.txt").write_text("same")
    (tmp_path / "b.txt").write_text("same")
    duplicates = find_duplicates(str(tmp_path))

    remove_duplicates(duplicates, dry_run=False, keep="first")

    remaining = list(tmp_path.iterdir())
    assert len(remaining) == 1


def os_basenames(paths):
    import os

    return [os.path.basename(p) for p in paths]
