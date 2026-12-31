import os
import subprocess
import time
import xml.etree.ElementTree as ElementTree

import pytest

from autotoolkit.cli import main
from autotoolkit.commands import auto_tidy

from .helpers import files


@pytest.fixture
def scheduler(tmp_path, monkeypatch):
    """Record what would be scheduled, without touching this computer's scheduler."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "settings"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "settings"))
    lines = ["0 5 * * * someone-elses-job"]
    if os.name == "nt":
        done = subprocess.CompletedProcess([], 0, "", "")
        monkeypatch.setattr(auto_tidy, "_schtasks", lambda *arguments: lines.append(arguments) or done)
    else:
        monkeypatch.setattr(auto_tidy, "_read_crontab", lambda: list(lines))
        monkeypatch.setattr(auto_tidy, "_write_crontab", lambda new: lines.__setitem__(slice(None), new))
    return lines


def test_start_change_and_stop(tmp_path, scheduler, capsys):
    folder = tmp_path / "My Desktop"
    folder.mkdir()
    main(["tidy", str(folder), "--time", "9:05"])
    main(["tidy", str(folder), "--every", "week"])  # replaces the first
    assert [s["every"] for s in auto_tidy.list_schedules()] == ["week"]
    if os.name != "nt":
        assert len(scheduler) == 2 and scheduler[0].endswith("someone-elses-job")
    main(["tidy", str(folder), "--stop"])
    assert auto_tidy.list_schedules() == []
    if os.name != "nt":
        assert scheduler == ["0 5 * * * someone-elses-job"]
    main(["tidy", "--list"])
    assert "No folders" in capsys.readouterr().out


@pytest.mark.parametrize("time_text", ["24:00", "9", "9:60", "; rm -rf"])
def test_bad_times_are_refused(tmp_path, scheduler, time_text):
    folder = tmp_path / "d"
    folder.mkdir()
    with pytest.raises(SystemExit, match="is not a time"):
        main(["tidy", str(folder), "--time", time_text])


def test_folder_names_cannot_break_out_of_the_schedule():
    command = ["app.exe", "--tidy", 'C:/a & b "<c>/100% done']
    root = ElementTree.fromstring(auto_tidy.task_xml(command, "week", "9:05", 6).split("?>", 1)[1])
    text = {element.tag.rsplit("}", 1)[-1]: element.text for element in root.iter()}
    assert text["Arguments"] == subprocess.list2cmdline(command[1:])
    assert "Sunday" in text and text["StartBoundary"].endswith("T09:05:00")
    line = auto_tidy.cron_line("name", ["app", "--tidy", "/a b; rm -rf ~/100%"], "week", "9:05", 6)
    assert line == r"5 9 * * 0 app --tidy '/a b; rm -rf ~/100\%' # name"


def test_one_automatic_run(tmp_path):
    for name in ("old.txt", "new.txt"):
        (tmp_path / name).write_text("1")
    then = time.time() - 10 * 86400
    os.utime(tmp_path / "old.txt", (then, then))
    main(["app", "--tidy", "--older-than", "7", "--language", "ar", str(tmp_path)])
    assert set(files(tmp_path)) == {"مستندات/old.txt", "new.txt"}
    main(["organize", str(tmp_path), "--undo"])
    assert set(files(tmp_path)) == {"old.txt", "new.txt"}
