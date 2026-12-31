"""Organize a folder automatically, every day or every week.

The computer's own scheduler starts each run (Task Scheduler on Windows, cron
elsewhere), so nothing has to stay open. A run only organizes: it never
deletes, and it can be undone in the app or with `organize --undo`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from xml.sax.saxutils import escape

from .._common import ORGANIZE_LOG, atomic_path, require_safe_directory
from ..default_config import config_for
from .file_organizer import is_project, organize

HOW_OFTEN = ("day", "week")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def tidy_now(folder: str, older_than_days: int, language: str = "en") -> List[dict]:
    """One automatic run. The scheduler starts this."""
    require_safe_directory(folder)
    if is_project(folder):
        raise SystemExit(f"Refusing to organize {folder}: it is a coding project.")
    return organize(
        folder,
        config_for(language),
        log_file=os.path.join(folder, ORGANIZE_LOG),
        older_than_days=older_than_days or None,
    )


# The list of schedules, so they can be shown and removed


def _settings_file() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home()) / "AutoToolkit"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autotoolkit"
    return base / "auto-tidy.json"


def list_schedules() -> List[dict]:
    try:
        schedules = json.loads(_settings_file().read_text(encoding="utf-8"))
        return [s for s in schedules if {"folder", "every", "time", "days"} <= set(s)]
    except (OSError, ValueError, TypeError):
        return []


def _remember(schedules: List[dict]) -> None:
    path = _settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with atomic_path(str(path)) as temporary:
        Path(temporary).write_text(json.dumps(schedules, indent=1, ensure_ascii=False), encoding="utf-8")


def _same_folder(first: str, second: str) -> bool:
    return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))


def _task_name(folder: str) -> str:
    return "AutoToolkit-" + hashlib.sha256(os.path.normcase(os.path.abspath(folder)).encode()).hexdigest()[:12]


def _command(folder: str, days: int, language: str) -> List[str]:
    options = ["--tidy", "--older-than", str(days), "--language", language, os.path.abspath(folder)]
    if getattr(sys, "frozen", False):  # running as AutoToolkit.exe
        return [sys.executable, *options]
    python = sys.executable
    if os.name == "nt":  # pythonw doesn't flash a black window
        quiet = os.path.join(os.path.dirname(python), "pythonw.exe")
        python = quiet if os.path.exists(quiet) else python
    return [python, "-m", "autotoolkit", "app", *options]


def start(folder: str, every: str = "day", time: str = "18:00", days: int = 7, language: str = "en") -> dict:
    """Schedule a folder, replacing any schedule it already had."""
    require_safe_directory(folder)
    if is_project(folder):
        raise ValueError("this is a coding project, and sorting its files would break it")
    if every not in HOW_OFTEN:
        raise ValueError("choose day or week")
    if not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", time):
        raise ValueError(f"'{time}' is not a time such as 18:00")
    folder = os.path.abspath(folder)
    weekday = datetime.now().weekday()
    command = _command(folder, days, language)
    if os.name == "nt":
        _start_on_windows(_task_name(folder), command, every, time, weekday)
    else:
        _start_with_cron(_task_name(folder), command, every, time, weekday)
    schedule = {"folder": folder, "every": every, "time": time, "days": days}
    _remember([s for s in list_schedules() if not _same_folder(s["folder"], folder)] + [schedule])
    return schedule


def stop(folder: str) -> None:
    """Remove a folder's schedule."""
    name = _task_name(folder)
    if os.name == "nt":
        if _schtasks("/Query", "/TN", name).returncode == 0:
            _check(_schtasks("/Delete", "/TN", name, "/F"))
    else:
        _write_crontab([line for line in _read_crontab() if not line.endswith(f"# {name}")])
    _remember([s for s in list_schedules() if not _same_folder(s["folder"], folder)])


def stop_all() -> None:
    for schedule in list_schedules():
        stop(schedule["folder"])


# Windows


def _schtasks(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["schtasks", *arguments], capture_output=True, text=True, errors="replace", creationflags=0x08000000  # no black window
    )


def _check(result: subprocess.CompletedProcess) -> None:
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip() or "the scheduler refused")


def task_xml(command: List[str], every: str, time: str, weekday: int) -> str:
    """Describe the task. XML, because the plain options can't catch up on missed runs."""
    hour, minute = time.split(":")
    begins = f"{datetime.now():%Y-%m-%d}T{int(hour):02}:{minute}:00"
    if every == "day":
        repeat = "<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>"
    else:
        repeat = f"<ScheduleByWeek><WeeksInterval>1</WeeksInterval><DaysOfWeek><{DAYS[weekday]} /></DaysOfWeek></ScheduleByWeek>"
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Auto Toolkit: organizes a folder automatically</Description></RegistrationInfo>
  <Triggers><CalendarTrigger><StartBoundary>{begins}</StartBoundary><Enabled>true</Enabled>{repeat}</CalendarTrigger></Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author"><Exec>
    <Command>{escape(command[0])}</Command>
    <Arguments>{escape(subprocess.list2cmdline(command[1:]))}</Arguments>
  </Exec></Actions>
</Task>
"""


def _start_on_windows(name: str, command: List[str], every: str, time: str, weekday: int) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "task.xml")
        Path(path).write_text(task_xml(command, every, time, weekday), encoding="utf-16")
        _check(_schtasks("/Create", "/TN", name, "/XML", path, "/F"))


# Mac and Linux


def _read_crontab() -> List[str]:
    if not shutil.which("crontab"):
        raise RuntimeError("cron is needed for automatic runs. Install it with your package manager.")
    result = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return result.stdout.splitlines() if result.returncode == 0 else []


def _write_crontab(lines: List[str]) -> None:
    _check(subprocess.run(["crontab", "-"], input="".join(f"{line}\n" for line in lines), capture_output=True, text=True))


def cron_line(name: str, command: List[str], every: str, time: str, weekday: int) -> str:
    hour, minute = time.split(":")
    day = "*" if every == "day" else str((weekday + 1) % 7)  # cron counts from Sunday
    # In a crontab, % means "new line" unless it's escaped.
    return f"{int(minute)} {int(hour)} * * {day} {shlex.join(command)} # {name}".replace("%", r"\%")


def _start_with_cron(name: str, command: List[str], every: str, time: str, weekday: int) -> None:
    lines = [line for line in _read_crontab() if not line.endswith(f"# {name}")]
    _write_crontab(lines + [cron_line(name, command, every, time, weekday)])


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Organize a folder automatically, every day or week.")
    parser.add_argument("folder", nargs="?", help="Folder to keep tidy")
    parser.add_argument("--every", choices=HOW_OFTEN, default="day", help="How often (default: day)")
    parser.add_argument("--time", default="18:00", help="When, on the 24-hour clock (default: 18:00)")
    parser.add_argument("--older-than", type=int, default=7, metavar="DAYS", help="Leave files changed more recently (default: 7)")
    parser.add_argument("--stop", action="store_true", help="Stop tidying the folder")
    parser.add_argument("--list", action="store_true", help="List the folders being tidied")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)
    if args.list or not args.folder:
        schedules = list_schedules()
        for s in schedules:
            print(f"{s['folder']}  every {s['every']} at {s['time']}, files older than {s['days']} day(s)")
        if not schedules:
            print("No folders are being tidied automatically.")
        return
    if args.older_than < 0:
        raise SystemExit("--older-than must be 0 or more.")
    try:
        if args.stop:
            stop(args.folder)
            print(f"Stopped tidying {args.folder}.")
        else:
            start(args.folder, args.every, args.time, args.older_than)
            print(f"{args.folder} will be tidied every {args.every} at {args.time}.")
    except (ValueError, RuntimeError) as e:
        raise SystemExit(f"Can't do that: {e}")


if __name__ == "__main__":
    main()
