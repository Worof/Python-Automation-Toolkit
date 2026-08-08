from autotoolkit.bulk_renamer import apply_renames, plan_renames, undo_renames


def test_plan_renames_with_pattern(tmp_path):
    (tmp_path / "IMG_001.jpg").write_text("x")
    (tmp_path / "IMG_002.jpg").write_text("x")

    plan = plan_renames(str(tmp_path), pattern="IMG_", replacement="vacation_")

    assert ("IMG_001.jpg", "vacation_001.jpg") in plan
    assert ("IMG_002.jpg", "vacation_002.jpg") in plan


def test_plan_renames_with_sequence(tmp_path):
    (tmp_path / "a.jpg").write_text("x")
    (tmp_path / "b.jpg").write_text("x")

    plan = plan_renames(str(tmp_path), sequence_start=1, sequence_digits=2)

    names = [new for _old, new in plan]
    assert names == ["a_01.jpg", "b_02.jpg"]


def test_apply_and_undo_renames(tmp_path):
    (tmp_path / "old.txt").write_text("content")
    log_file = tmp_path / "log.json"

    plan = plan_renames(str(tmp_path), pattern="old", replacement="new")
    apply_renames(str(tmp_path), plan, dry_run=False, log_file=str(log_file))

    assert (tmp_path / "new.txt").exists()
    assert not (tmp_path / "old.txt").exists()

    undo_renames(str(log_file))

    assert (tmp_path / "old.txt").exists()
    assert not (tmp_path / "new.txt").exists()


def test_apply_renames_skips_existing_target(tmp_path):
    (tmp_path / "old.txt").write_text("content")
    (tmp_path / "new.txt").write_text("existing")

    plan = [("old.txt", "new.txt")]
    performed = apply_renames(str(tmp_path), plan, dry_run=False)

    assert performed == []
    assert (tmp_path / "old.txt").exists()
