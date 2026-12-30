import time

import pytest

from autotoolkit.app import App, config_for
from autotoolkit.app_texts import ARABIC_FOLDERS, TEXTS
from autotoolkit.default_config import DEFAULT_EXTENSION_MAP

from .helpers import files


@pytest.fixture
def root():
    tk = pytest.importorskip("tkinter")
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    yield window
    window.destroy()


def wait(app):
    deadline = time.monotonic() + 10
    while app.busy:
        assert time.monotonic() < deadline, "the app got stuck"
        app.root.update()
        time.sleep(0.01)


def enabled(button):
    return not button.instate(["disabled"])


def test_every_text_is_translated():
    assert set(TEXTS["en"]) == set(TEXTS["ar"])
    assert set(ARABIC_FOLDERS) == set(DEFAULT_EXTENSION_MAP)
    assert list(config_for("ar").values()) == list(DEFAULT_EXTENSION_MAP.values())


def test_preview_changes_nothing_then_organize_and_undo(root, tmp_path):
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / "b.jpg").write_text("2")
    app = App(root, "en", str(tmp_path))
    wait(app)
    assert files(tmp_path) == {"a.txt": "1", "b.jpg": "2"}
    assert [app.table.item(row, "values") for row in app.table.get_children()] == [("a.txt", "Documents"), ("b.jpg", "Images")]
    assert enabled(app.organize_button) and not enabled(app.undo_button)

    app.organize_button.invoke()
    wait(app)
    assert files(tmp_path) == {"Documents/a.txt": "1", "Images/b.jpg": "2"}
    assert app.status.cget("text") == "Files moved: 2."
    assert enabled(app.undo_button) and not enabled(app.organize_button)

    app.undo_button.invoke()
    wait(app)
    assert files(tmp_path) == {"a.txt": "1", "b.jpg": "2"}


def test_conflicts_are_shown_and_left_alone(root, tmp_path):
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Documents" / "a.txt").write_text("old")
    (tmp_path / "a.txt").write_text("new")
    app = App(root, "en", str(tmp_path))
    wait(app)
    assert not enabled(app.organize_button)
    assert "already in Documents" in app.table.item(app.table.get_children()[0], "values")[1]


def test_age_filter_and_bad_input(root, tmp_path):
    (tmp_path / "a.txt").write_text("1")
    app = App(root, "en", str(tmp_path))
    wait(app)
    app.age_check.invoke()
    wait(app)
    assert app.plan == []
    app.days.set("soon")
    app.days_changed()
    assert "whole number" in app.status.cget("text")


def test_switching_to_arabic_updates_folder_names(root, tmp_path):
    (tmp_path / "a.txt").write_text("1")
    app = App(root, "en", str(tmp_path))
    wait(app)
    app.switch_button.invoke()
    wait(app)
    assert app.plan[0].folder == "مستندات"
    app.organize_button.invoke()
    wait(app)
    assert files(tmp_path) == {"مستندات/a.txt": "1"}


def test_unsafe_folder_is_refused(root, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / "a.txt").write_text("1")
    app = App(root, "en", str(tmp_path))
    assert app.folder is None and not enabled(app.organize_button)
    assert "can't be organized" in app.status.cget("text")
