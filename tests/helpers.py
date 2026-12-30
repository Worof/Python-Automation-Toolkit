"""Helpers shared by the tests."""

import pytest


def files(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_text()
        for p in folder.rglob("*")
        if p.is_file() and not p.name.startswith(".autotoolkit")
    }


def symlink(link, target):
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks not available")
