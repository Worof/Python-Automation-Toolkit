from autotoolkit.disk_usage import human_readable, scan_directory


def test_human_readable_formats_bytes():
    assert human_readable(500) == "500.0 B"
    assert human_readable(2048) == "2.0 KB"
    assert human_readable(5 * 1024 * 1024) == "5.0 MB"


def test_scan_directory_totals_nested_files(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"x" * 100)
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "b.txt").write_bytes(b"x" * 200)

    total, file_sizes, dir_sizes = scan_directory(str(tmp_path))

    assert total == 300
    assert len(file_sizes) == 2
    assert dir_sizes[str(tmp_path)] == 300
    assert dir_sizes[str(sub)] == 200
