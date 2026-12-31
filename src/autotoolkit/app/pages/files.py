"""Tools for keeping folders in order."""

from __future__ import annotations

import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional, Tuple

from ... import history
from ..._common import ORGANIZE_LOG, RENAME_LOG
from ...default_config import config_for
from ..system import open_file
from .base import Page, readable_size, whole_number


class OrganizePage(Page):
    key = "organize"
    columns = (("file", 380), ("goes_to", 300))

    def setup(self) -> None:
        self.use_age = tk.BooleanVar(self.app, False)
        self.days = tk.StringVar(self.app, "30")

    def reset(self) -> None:
        super().reset()
        self.plan: list = []

    def options(self, card) -> None:
        line = self.line(card)
        self.age_check = self.check(line, "older", self.use_age, self.preview)
        box = self.entry(line, self.days, 64)
        box.bind("<Return>", lambda _event: self.preview())
        box.bind("<FocusOut>", lambda _event: self.use_age.get() and self.preview())
        self.label(line, self.text("days")).pack(side=self.app.start)

    def opened(self) -> None:
        self.preview()

    def rows(self) -> list:
        from ...commands.file_organizer import EXISTS

        rows = []
        for move in self.plan:
            note = move.folder
            if move.skip:
                note = self.text("exists", folder=move.folder) if move.skip == EXISTS else self.text("sensitive")
            rows.append(((move.filename, note), bool(move.skip)))
        return rows

    def actions(self) -> list:
        count = sum(move.skip is None for move in self.plan)
        return [
            ("go", self.text("organize_go", count=count) if count else self.text("organize"), self.go, "primary", count > 0),
            self.undo_action(ORGANIZE_LOG, self.undo),
        ]

    def preview(self, message: Optional[tuple] = None, notes: Optional[List[str]] = None) -> None:
        """List what would move. message replaces the usual summary."""
        from ...commands.file_organizer import is_project, plan_moves

        if not self.app.folder or self.app.busy:
            return
        if is_project(self.app.folder):
            self.plan, self.message = [], message or ("organize_project", {})
            self.update()
            return
        days = None
        if self.use_age.get():
            days = whole_number(self.days.get())
            if days is None:
                self.plan, self.message = [], ("number", {})
                self.update()
                return
        folder, config, log_file = self.app.folder, config_for(self.app.language), self.log_file(ORGANIZE_LOG)

        def finished(plan: list) -> None:
            self.plan = plan
            self.notes = (notes or []) + self.notes
            ready = sum(move.skip is None for move in plan)
            summary = ("organize_ready", {"count": ready, "skipped": len(plan) - ready})
            self.message = message or (summary if plan else ("organize_none", {}))

        self.app.run(lambda: plan_moves(folder, config, days, log_file), finished)

    def go(self) -> None:
        from ...commands.file_organizer import apply_moves

        folder, plan, log_file = self.app.folder, self.plan, self.log_file(ORGANIZE_LOG)
        wanted = sum(move.skip is None for move in plan)

        def finished(moves: list) -> None:
            failed = wanted - len(moves)
            key = "organize_partly" if failed else "organize_done"
            self.preview((key, {"count": len(moves), "failed": failed}), self.notes)

        self.app.run(lambda: apply_moves(folder, plan, log_file), finished)

    def undo(self) -> None:
        from ...commands.file_organizer import undo_last_operation

        folder, log_file = self.app.folder, self.log_file(ORGANIZE_LOG)

        def finished(result) -> None:
            key = "undo_failed" if result.failed else "undone"
            self.preview((key, {"count": result.reverted, "failed": result.failed}), self.notes)

        self.app.run(lambda: undo_last_operation(log_file, folder), finished)


class RenamePage(Page):
    key = "rename"
    columns = (("file", 340), ("new_name", 340))

    def setup(self) -> None:
        self.values = {name: tk.StringVar(self.app) for name in ("find", "replace", "prefix", "suffix")}
        self.use_numbers = tk.BooleanVar(self.app, False)
        self.first = tk.StringVar(self.app, "1")
        self.timer: Optional[str] = None
        for variable in (*self.values.values(), self.first):
            variable.trace_add("write", self.typed)

    def reset(self) -> None:
        super().reset()
        self.plan: list = []

    def options(self, card) -> None:
        for pair in (("find", "replace"), ("prefix", "suffix")):
            line = self.line(card)
            for name in pair:
                self.field(line, name, self.values[name], expand=True)
        line = self.line(card)
        self.check(line, "numbering", self.use_numbers, self.preview)
        self.entry(line, self.first, 64)

    def typed(self, *_args) -> None:
        """Preview once typing pauses, rather than on every letter."""
        if self.timer:
            self.app.after_cancel(self.timer)
        self.timer = self.app.after(300, self.preview)

    def opened(self) -> None:
        self.preview()

    def rows(self) -> list:
        return [(pair, False) for pair in self.plan]

    def actions(self) -> list:
        count = len(self.plan)
        return [
            ("go", self.text("rename_go", count=count) if count else self.text("rename"), self.go, "primary", count > 0),
            self.undo_action(RENAME_LOG, self.undo),
        ]

    def preview(self, message: Optional[tuple] = None, notes: Optional[List[str]] = None) -> None:
        from ...commands.bulk_renamer import plan_renames, resolve_conflicts

        self.timer = None
        if self.app.page is not self or not self.app.folder:
            return
        if self.app.busy:
            self.typed()
            return
        first = whole_number(self.first.get()) if self.use_numbers.get() else None
        if self.use_numbers.get() and first is None:
            self.plan, self.message = [], ("number", {})
            self.update()
            return
        folder = self.app.folder
        find, replace, prefix, suffix = (self.values[name].get() for name in ("find", "replace", "prefix", "suffix"))

        def work() -> list:
            plan = plan_renames(
                folder,
                # People type plain text here, not regular expressions.
                pattern=re.escape(find) if find else None,
                replacement=replace.replace("\\", "\\\\"),
                prefix=prefix,
                suffix=suffix,
                sequence_start=first,
            )
            return resolve_conflicts(folder, plan)

        def finished(plan: list) -> None:
            self.plan = plan
            self.notes = (notes or []) + self.notes
            self.message = message or (("rename_ready", {"count": len(plan)}) if plan else ("rename_none", {}))

        self.app.run(work, finished)

    def go(self) -> None:
        from ...commands.bulk_renamer import apply_renames

        folder, plan, log_file = self.app.folder, self.plan, self.log_file(RENAME_LOG)

        def finished(renamed: list) -> None:
            # Clear the form, or the same change would be offered again on the new names.
            for variable in self.values.values():
                variable.set("")
            self.use_numbers.set(False)
            if self.timer:
                self.app.after_cancel(self.timer)
            self.preview(("rename_done", {"count": len(renamed)}), self.notes)

        self.app.run(lambda: apply_renames(folder, plan, log_file=log_file), finished)

    def undo(self) -> None:
        from ...commands.bulk_renamer import undo_renames

        folder, log_file = self.app.folder, self.log_file(RENAME_LOG)
        before = len(history.load_runs(log_file)[-1]["changes"])

        def work() -> Tuple[int, int]:
            if undo_renames(log_file, folder):
                return before, 0
            failed = len(history.load_runs(log_file)[-1]["changes"])
            return before - failed, failed

        def finished(result: Tuple[int, int]) -> None:
            count, failed = result
            self.preview(("undo_failed" if failed else "undone", {"count": count, "failed": failed}), self.notes)

        self.app.run(work, finished)


class DuplicatesPage(Page):
    key = "duplicates"
    columns = (("file", 460), ("size", 90), ("copy", 130))

    def reset(self) -> None:
        super().reset()
        self.groups: Dict[str, List[str]] = {}
        self.sizes: Dict[str, int] = {}

    def opened(self) -> None:
        if self.app.folder and self.message[0] == "pick_folder":
            self.message = ("blank", {})
            self.update()

    def rows(self) -> list:
        rows = []
        for paths in self.groups.values():
            for number, path in enumerate(sorted(paths)):
                status = self.text("extra" if number else "keep")
                rows.append(((os.path.relpath(path, self.app.folder), readable_size(self.sizes[path]), status), number == 0))
        return rows

    def actions(self) -> list:
        extra = sum(len(paths) - 1 for paths in self.groups.values())
        actions = [("go", self.text("duplicates_go"), self.go, "plain" if extra else "primary", bool(self.app.folder))]
        if extra:
            actions.append(("remove", self.text("duplicates_remove", count=extra), self.remove, "danger", True))
        return actions

    def go(self) -> None:
        from ...commands.duplicate_finder import find_duplicates

        folder = self.app.folder

        def work() -> tuple:
            groups = find_duplicates(folder)
            return groups, {path: os.path.getsize(path) for paths in groups.values() for path in paths}

        def finished(result: tuple) -> None:
            self.groups, self.sizes = result
            extra = [path for paths in self.groups.values() for path in sorted(paths)[1:]]
            self.message = ("duplicates_found", {"count": len(extra), "size": readable_size(sum(self.sizes[p] for p in extra))}) if extra else ("duplicates_none", {})

        self.app.run(work, finished)

    def remove(self) -> None:
        from send2trash import send2trash

        from ...commands.duplicate_finder import remove_duplicates

        groups = self.groups
        extra = sum(len(paths) - 1 for paths in groups.values())
        if not messagebox.askyesno("Auto Toolkit", self.text("duplicates_ask", count=extra), parent=self.app):
            return

        def finished(removed: List[str]) -> None:
            self.groups = {}
            self.message = ("duplicates_done", {"count": len(removed)})

        self.app.run(lambda: remove_duplicates(groups, dry_run=False, remove=send2trash), finished)


class DiskPage(Page):
    key = "disk"
    columns = (("file", 460), ("kind", 90), ("size", 110))

    def reset(self) -> None:
        super().reset()
        self.largest: list = []

    def opened(self) -> None:
        if self.app.folder and self.message[0] == "pick_folder":
            self.go()

    def rows(self) -> list:
        return [((path, self.text(kind), readable_size(size)), False) for path, kind, size in self.largest]

    def actions(self) -> list:
        return [("go", self.text("disk_go"), self.go, "primary", bool(self.app.folder))]

    def go(self) -> None:
        from ...commands.disk_usage import scan_directory

        folder = self.app.folder

        def work() -> tuple:
            total, files, folders = scan_directory(folder)
            items = [(os.path.relpath(path, folder), "is_file", size) for path, size in files]
            items += [(os.path.relpath(path, folder), "is_folder", size) for path, size in folders.items()]
            items = sorted((item for item in items if item[0] != "."), key=lambda item: -item[2])
            return total, len(files), items[:100]

        def finished(result: tuple) -> None:
            total, count, self.largest = result
            self.message = ("disk_done", {"size": readable_size(total), "count": count})

        self.app.run(work, finished)


class TidyPage(Page):
    """Schedules Organize for the chosen folder."""

    key = "tidy"
    columns = (("folder", 420), ("when", 220))

    def setup(self) -> None:
        self.every = "day"
        self.time = tk.StringVar(self.app, "18:00")
        self.days = tk.StringVar(self.app, "7")

    def reset(self) -> None:
        super().reset()
        self.schedules: List[dict] = []

    def options(self, card) -> None:
        line = self.line(card)
        self.label(line, self.text("every")).pack(side=self.app.start)
        choices = {"day": self.text("each_day"), "week": self.text("each_week")}
        self.menu(line, choices, self.every, lambda value: setattr(self, "every", value), 130)
        self.field(line, "at_time", self.time, 70)
        line = self.line(card)
        self.field(line, "older", self.days, 60)
        self.label(line, self.text("days")).pack(side=self.app.start)

    def opened(self) -> None:
        from ...commands.auto_tidy import list_schedules

        self.schedules = list_schedules()
        if self.message[0] in ("pick_folder", "blank"):
            self.message = ("blank" if self.app.folder else "pick_folder", {})
        self.update()

    def rows(self) -> list:
        return [((s["folder"], self.text(f"every_{s['every']}", time=s["time"])), False) for s in self.schedules]

    def actions(self) -> list:
        folder = os.path.normcase(self.app.folder or "")
        scheduled = any(os.path.normcase(s["folder"]) == folder for s in self.schedules)
        return [
            ("go", self.text("tidy_change" if scheduled else "tidy_go"), self.go, "primary", bool(folder)),
            ("stop", self.text("tidy_stop"), self.stop, "plain", scheduled),
        ]

    def go(self) -> None:
        from ...commands.auto_tidy import list_schedules, start
        from ...commands.file_organizer import is_project

        days = whole_number(self.days.get())
        if days is None:
            self.say("number")
            return
        if not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", self.time.get().strip()):
            self.say("bad_time")
            return
        if is_project(self.app.folder):
            self.say("organize_project")
            return
        folder, every, time, language = self.app.folder, self.every, self.time.get().strip(), self.app.language

        def finished(_schedule: dict) -> None:
            self.schedules = list_schedules()
            self.message = ("tidy_on", {})

        self.app.run(lambda: start(folder, every, time, days, language), finished)

    def stop(self) -> None:
        from ...commands.auto_tidy import list_schedules, stop

        folder = self.app.folder

        def finished(_result: None) -> None:
            self.schedules = list_schedules()
            self.message = ("tidy_off", {})

        self.app.run(lambda: stop(folder), finished)


class BackupPage(Page):
    key = "backup"
    columns = (("file", 460), ("backup_status", 160))

    def setup(self) -> None:
        self.destination: Optional[str] = None

    def reset(self) -> None:
        super().reset()
        self.plan = None

    def options(self, card) -> None:
        self.picker(self.line(card), "choose_backup", self.destination, "no_backup", self.choose_destination)

    def choose_destination(self) -> None:
        folder = filedialog.askdirectory(parent=self.app, mustexist=True)
        if folder:
            self.set_destination(folder)

    def set_destination(self, folder: str) -> None:
        self.destination, self.plan, self.message = os.path.normpath(folder), None, ("blank", {})
        self.rebuild()

    def rows(self) -> list:
        if not self.plan:
            return []
        rows = [((name, self.text("is_new")), False) for name in self.plan.new]
        return rows + [((name, self.text("is_changed")), False) for name in self.plan.changed]

    def actions(self) -> list:
        count = len(self.plan.new) + len(self.plan.changed) if self.plan else 0
        ready = bool(self.app.folder and self.destination)
        return [
            ("check", self.text("backup_check"), self.check_folders, "plain" if count else "primary", ready),
            ("go", self.text("backup_go", count=count), self.go, "primary", count > 0),
        ]

    def check_folders(self) -> None:
        from ...commands.backup import plan_backup

        folder, destination = self.app.folder, self.destination

        def finished(plan) -> None:
            self.plan = plan
            count = len(plan.new) + len(plan.changed)
            self.message = ("backup_ready", {"count": count, "size": readable_size(plan.size)}) if count else ("backup_none", {})

        self.app.run(lambda: plan_backup(folder, destination), finished)

    def go(self) -> None:
        from ...commands.backup import run_backup

        plan = self.plan
        wanted = len(plan.new) + len(plan.changed)

        def finished(copied: List[str]) -> None:
            self.plan = None
            failed = wanted - len(copied)
            self.message = ("backup_partly" if failed else "backup_done", {"count": len(copied), "failed": failed})

        self.app.run(lambda: run_backup(plan), finished)


class FindPage(Page):
    key = "find_text"
    columns = (("file", 230), ("place", 90), ("found_text", 420))

    def setup(self) -> None:
        self.words = tk.StringVar(self.app, "")

    def reset(self) -> None:
        super().reset()
        self.matches: list = []

    def options(self, card) -> None:
        box = self.field(self.line(card), "words", self.words, expand=True)
        box.bind("<Return>", lambda _event: self.go())

    def opened(self) -> None:
        if self.app.folder and self.message[0] == "pick_folder":
            self.say("blank")

    def rows(self) -> list:
        return [
            ((os.path.relpath(match.path, self.app.folder), self.place(match.place), match.snippet), False)
            for match in self.matches
        ]

    def place(self, place: str) -> str:
        """Translate "page 3" and keep the number or sheet name."""
        kind, _, rest = place.partition(" ")
        return f"{self.text(kind)} {rest}" if kind else ""

    def open_row(self, number: int) -> None:
        open_file(self.matches[number].path)

    def actions(self) -> list:
        return [("go", self.text("find_text_go"), self.go, "primary", bool(self.app.folder))]

    def go(self) -> None:
        from ...commands.text_search import search

        folder, words = self.app.folder, self.words.get().strip()
        if not folder:
            return
        if not words:
            self.say("type_words")
            return

        def finished(result: tuple) -> None:
            self.matches, read = result
            self.message = ("find_text_done", {"count": len(self.matches), "read": read})

        self.app.run(lambda: search(folder, words), finished)
