import os
import string

import pytest

from autotoolkit.app.texts import TEXTS
from autotoolkit.default_config import ARABIC_FOLDERS, DEFAULT_EXTENSION_MAP

from .helpers import files


@pytest.fixture
def make_app():
    tk = pytest.importorskip("tkinter")
    pytest.importorskip("customtkinter")
    from autotoolkit.app.window import App

    apps = []

    def make(language="en", folder=None):
        try:
            app = App(language, str(folder) if folder else None)
        except tk.TclError:
            pytest.skip("no display")
        apps.append(app)
        wait(app)
        return app

    yield make
    crashed = [app.page.key for app in apps if app.crashed]
    for app in apps:
        app.destroy()
    assert not crashed


def wait(app):
    from autotoolkit.app.selftest import wait as wait_for

    wait_for(app, 20)


def click(app, name):
    app.page.buttons[name].invoke()
    wait(app)


def enabled(app, name):
    return app.page.buttons[name].cget("state") != "disabled"


def shown(app):
    return [app.page.table.item(row, "values") for row in app.page.table.get_children()]


def test_every_text_is_translated_with_the_same_blanks():
    def blanks(text):
        return {name for _, name, _, _ in string.Formatter().parse(text) if name}

    assert set(TEXTS["en"]) == set(TEXTS["ar"])
    assert set(ARABIC_FOLDERS) == set(DEFAULT_EXTENSION_MAP)
    for key, english in TEXTS["en"].items():
        # Arabic wording may show a number in places where English doesn't.
        assert blanks(english) == blanks(TEXTS["ar"][key]) or key.endswith("_go"), key


def test_every_command_has_a_page():
    pytest.importorskip("customtkinter")
    from autotoolkit.app.icons import ICONS
    from autotoolkit.app.pages import PAGES
    from autotoolkit.cli import SUBCOMMANDS

    assert len(PAGES) == len(SUBCOMMANDS) - 1  # all but "app" itself
    assert set(ICONS) == set(PAGES)
    for key in PAGES:
        assert {key, f"{key}_hint"} <= set(TEXTS["en"])


@pytest.mark.parametrize("language", ["en", "ar"])
def test_every_page_opens(make_app, tmp_path, language):
    (tmp_path / "a.txt").write_text("1")
    app = make_app(language, tmp_path)
    for key in app.pages:
        app.show(key)
        wait(app)
        assert app.page.key == key and app.page.buttons
    assert files(tmp_path) == {"a.txt": "1"}


def test_organize_previews_then_moves_then_undoes(make_app, tmp_path):
    (tmp_path / "a.txt").write_text("1")
    (tmp_path / "b.jpg").write_text("2")
    app = make_app("en", tmp_path)
    assert files(tmp_path) == {"a.txt": "1", "b.jpg": "2"}
    assert shown(app) == [("a.txt", "Documents"), ("b.jpg", "Images")]
    assert enabled(app, "go") and not enabled(app, "undo")

    click(app, "go")
    assert files(tmp_path) == {"Documents/a.txt": "1", "Images/b.jpg": "2"}
    assert app.page.status.cget("text") == "Moved 2 files."
    assert enabled(app, "undo") and not enabled(app, "go")

    click(app, "undo")
    assert files(tmp_path) == {"a.txt": "1", "b.jpg": "2"}


def test_organize_shows_conflicts_and_leaves_them(make_app, tmp_path):
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Documents" / "a.txt").write_text("old")
    (tmp_path / "a.txt").write_text("new")
    app = make_app("en", tmp_path)
    assert not enabled(app, "go")
    assert "already in Documents" in shown(app)[0][1]


def test_organize_age_filter_and_bad_input(make_app, tmp_path):
    (tmp_path / "a.txt").write_text("1")
    app = make_app("en", tmp_path)
    app.page.use_age.set(True)
    app.page.preview()
    wait(app)
    assert app.page.plan == []
    app.page.days.set("soon")
    app.page.preview()
    assert "whole numbers" in app.page.status.cget("text")


def test_switching_to_arabic_updates_folder_names(make_app, tmp_path):
    (tmp_path / "a.txt").write_text("1")
    app = make_app("en", tmp_path)
    app.switch_button.invoke()
    wait(app)
    assert app.page.plan[0].folder == "مستندات"
    click(app, "go")
    assert files(tmp_path) == {"مستندات/a.txt": "1"}


def test_protected_folder_is_refused(make_app, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / "a.txt").write_text("1")
    app = make_app("en", tmp_path)
    assert app.folder is None and not enabled(app, "go")
    assert "protected" in app.page.status.cget("text")


def test_rename_treats_text_literally(make_app, tmp_path):
    (tmp_path / "a (1).txt").write_text("1")
    (tmp_path / "b.txt").write_text("2")
    app = make_app("en", tmp_path)
    app.show("rename")
    wait(app)
    app.page.values["find"].set(" (1)")
    app.page.values["replace"].set("\\1")
    if os.name == "nt":  # a backslash can't be in a Windows filename
        app.page.values["replace"].set("$1")
    app.page.preview()
    wait(app)
    new_name = shown(app)[0][1]
    assert len(shown(app)) == 1
    click(app, "go")
    assert files(tmp_path) == {new_name: "1", "b.txt": "2"}
    assert app.page.values["find"].get() == "" and not enabled(app, "go")
    click(app, "undo")
    assert files(tmp_path) == {"a (1).txt": "1", "b.txt": "2"}


@pytest.mark.parametrize("answer", [False, True])
def test_duplicates_asks_then_uses_the_recycle_bin(make_app, tmp_path, monkeypatch, answer):
    from autotoolkit.app.pages import files as pages

    recycled = []

    def recycle(path):
        recycled.append(path)

    monkeypatch.setattr(pages.messagebox, "askyesno", lambda *_args, **_kwargs: answer)
    monkeypatch.setattr("send2trash.send2trash", recycle)
    for name in ("a.txt", "b.txt", "c.txt"):
        (tmp_path / name).write_text("same")
    app = make_app("en", tmp_path)
    app.show("duplicates")
    click(app, "go")
    assert [row[2] for row in shown(app)] == ["Keep", "Extra copy", "Extra copy"]
    click(app, "remove")
    assert len(recycled) == (2 if answer else 0)
    assert len(files(tmp_path)) == 3  # never deleted directly


def test_changing_folder_clears_old_results(make_app, tmp_path):
    for folder in ("one", "two"):
        (tmp_path / folder).mkdir()
    for name in ("a", "b"):
        (tmp_path / "one" / name).write_text("same")
    app = make_app("en", tmp_path / "one")
    app.show("duplicates")
    click(app, "go")
    assert "remove" in app.page.buttons
    app.set_folder(str(tmp_path / "two"))
    wait(app)
    assert "remove" not in app.page.buttons and shown(app) == []


def test_problems_are_shown_not_raised(make_app, tmp_path):
    (tmp_path / "broken.png").write_text("not an image")
    app = make_app("en", tmp_path)
    app.show("images")
    click(app, "go")
    assert "broken.png" in app.page.notes_box.get("1.0", "end")

    (tmp_path / "broken.pdf").write_text("not a pdf")
    app.show("audio")
    app.page.set_pdf(str(tmp_path / "broken.pdf"))
    click(app, "go")
    assert app.page.message[0] == "error"

    app.show("web")
    app.page.address.set("not an address")
    click(app, "go")
    assert app.page.message[0] == "error"

    app.show("ports")
    app.page.first.set("9")
    app.page.last.set("1")
    click(app, "go")
    assert app.page.message[0] == "ports_range"


def test_english_counts_read_naturally(make_app):
    app = make_app()
    assert app.text("organize_done", count=1) == "Moved 1 file."
    assert app.text("duplicates_found", count=1, size="1 KB") == "1 extra copy is using 1 KB."
    assert app.text("ports_done", count=11) == "11 open ports."


def test_all_tools_through_the_window(monkeypatch):
    tk = pytest.importorskip("tkinter")
    pytest.importorskip("customtkinter")
    try:
        tk.Tk().destroy()
    except tk.TclError:
        pytest.skip("no display")
    pytest.importorskip("pyttsx3")
    from autotoolkit.app import selftest
    from autotoolkit.commands import pdf_to_audio

    # Speech engines differ between machines; the build workflow tests the real one.
    monkeypatch.setattr(pdf_to_audio, "text_to_audio", lambda _text, path, **_kw: open(path, "wb").write(b"0" * 2000))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    selftest.run()


def test_organize_page_explains_coding_projects(make_app, tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "a.py").write_text("1")
    app = make_app("en", tmp_path)
    assert not enabled(app, "go")
    assert "coding project" in app.page.status.cget("text")


def test_disk_space_lists_folders_and_files(make_app, tmp_path):
    (tmp_path / "big").mkdir()
    (tmp_path / "big" / "film.mp4").write_bytes(b"x" * 5000)
    app = make_app("en", tmp_path)
    app.show("disk")
    wait(app)
    assert {(row[0], row[1]) for row in shown(app)} == {("big", "Folder"), (os.path.join("big", "film.mp4"), "File")}


def test_pdf_page_reorders_before_merging(make_app, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    paths = []
    for name, width in (("one", 100), ("two", 200)):
        writer = pypdf.PdfWriter()
        writer.add_blank_page(width, 50)
        writer.write(tmp_path / f"{name}.pdf")
        paths.append(str(tmp_path / f"{name}.pdf"))
    app = make_app("en")
    app.show("pdf")
    app.page.add(paths)
    wait(app)
    app.update()
    app.page.table.selection_set(app.page.table.get_children()[1])
    click(app, "up")
    click(app, "go")
    merged = pypdf.PdfReader(str(tmp_path / "merged.pdf"))
    assert [int(page.mediabox.width) for page in merged.pages] == [200, 100]


def test_find_page_opens_the_file_you_double_click(make_app, tmp_path, monkeypatch):
    from autotoolkit.app.pages import files as pages

    opened = []
    monkeypatch.setattr(pages, "open_file", opened.append)
    (tmp_path / "a.txt").write_text("hello world")
    app = make_app("en", tmp_path)
    app.show("find_text")
    app.page.words.set("WORLD")
    click(app, "go")
    app.page.open_row(0)
    assert opened == [os.path.join(app.folder, "a.txt")]


def test_tidy_page_turns_on_and_off(make_app, tmp_path, monkeypatch):
    from autotoolkit.commands import auto_tidy

    schedules = []
    monkeypatch.setattr(auto_tidy, "list_schedules", lambda: list(schedules))
    monkeypatch.setattr(
        auto_tidy,
        "start",
        lambda folder, every, time, days, language: schedules.append(
            {"folder": folder, "every": every, "time": time, "days": days}
        ),
    )
    monkeypatch.setattr(auto_tidy, "stop", lambda folder: schedules.clear())
    app = make_app("en", tmp_path)
    app.show("tidy")
    app.page.time.set("25:00")
    click(app, "go")
    assert not schedules and app.page.message[0] == "bad_time"
    app.page.time.set("9:30")
    click(app, "go")
    assert shown(app)[0][1] == "Every day at 9:30" and enabled(app, "stop")
    click(app, "stop")
    assert not schedules and not enabled(app, "stop")


def leftover_timers(app):
    """Timers whose action no longer exists. Python can reuse the name, so one may trigger a new widget's action."""
    waiting = [app.tk.splitlist(app.tk.call("after", "info", timer)) for timer in app.tk.splitlist(app.tk.call("after", "info"))]
    names = [app.tk.splitlist(script)[0] for script, _kind in waiting]
    return [name for name in names if not app.tk.call("info", "commands", name)]


def test_closed_pages_leave_no_timers_behind(make_app, tmp_path):
    app = make_app("en", tmp_path)
    for _language in range(2):
        for key in app.pages:
            app.show(key)
            wait(app)
            app.update()
            assert leftover_timers(app) == []
        app.switch_language()
        wait(app)
        assert leftover_timers(app) == []
