"""A short, private staging directory for one fit, and its safe removal (Decision 0066).

A preset background alone needs 116 characters, so staging below the fit's own record would
exceed the Windows path limit in ordinary project folders. Staging therefore lives in the
project's cache as `.cache/f/<12 hex>`. A name proves nothing: a directory is deleted only when
it holds the record written here and that record names this directory and this parent.
Everything else is kept.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import stat
import time
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

from renderer_agent.scene_fitting import FitFailure

RECORD = "owner.json"
KIND = "evs-fit-staging-1"
NAME = re.compile(r"[0-9a-f]{12}")
TOKEN = re.compile(r"[0-9a-f]{32}")
ABANDONED_AFTER_SECONDS = 86_400


def open_staging(root: Path) -> Path:
    """Create this fit's staging below the resolved project root; sweep what crashes left."""
    area = root / ".cache" / "f"
    for directory in (area.parent, area):
        # Checked one level at a time: nothing may be created inside a redirected folder.
        with contextlib.suppress(FileExistsError):
            directory.mkdir()
        if not directory.is_dir() or directory.resolve() != directory:
            raise FitFailure("The project's cache area is redirected elsewhere; fitting needs it inside the project.")
    _sweep(area)
    staging = area / uuid4().hex[:12]
    staging.mkdir()
    record = {"kind": KIND, "name": staging.name, "parent": str(area), "token": uuid4().hex}
    try:
        (staging / RECORD).write_text(json.dumps(record), encoding="utf-8")
    except OSError:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return staging


def _sweep(area: Path) -> None:
    try:
        leftovers = list(area.iterdir())
    except OSError:
        return
    for leftover in leftovers:
        with contextlib.suppress(OSError):
            if NAME.fullmatch(leftover.name) and time.time() - leftover.lstat().st_mtime > ABANDONED_AFTER_SECONDS:
                close_staging(leftover)


def close_staging(staging: Path) -> None:
    """Delete one owned staging directory. The record goes last, so an interrupted deletion,
    for example of a file that a dying child still holds open, is finished by a later sweep."""
    with contextlib.suppress(OSError), _held(staging.parent) as area:
        with _held(staging) as descriptor:
            if not _owned(staging):
                return
            _delete_content(staging, descriptor)
            if _names(staging, descriptor) != [RECORD]:
                return
            _unlink(staging, RECORD, descriptor)
        # Removes an empty directory or a link itself, never what a link points to.
        os.rmdir(staging.name if area is not None else staging, dir_fd=area)


def _owned(staging: Path) -> bool:
    information = staging.lstat()
    if not stat.S_ISDIR(information.st_mode) or staging.is_junction() or staging.resolve() != staging:
        return False
    path = staging / RECORD
    if not stat.S_ISREG(path.lstat().st_mode):
        return False
    try:
        with path.open("rb") as file:
            record = json.loads(file.read(4096))
    except (ValueError, RecursionError):
        return False
    return (isinstance(record, dict) and record.get("kind") == KIND and record.get("name") == staging.name
            and NAME.fullmatch(staging.name) is not None and record.get("parent") == str(staging.parent)
            and isinstance(record.get("token"), str) and TOKEN.fullmatch(record["token"]) is not None)


def _names(directory: Path, descriptor: int | None) -> list[str]:
    return sorted(os.listdir(directory if descriptor is None else descriptor))


def _unlink(directory: Path, name: str, descriptor: int | None) -> None:
    os.unlink(directory / name if descriptor is None else name, dir_fd=descriptor)


def _delete_content(directory: Path, descriptor: int | None) -> None:
    for name in _names(directory, descriptor):
        if name == RECORD:
            continue
        with contextlib.suppress(OSError):
            path = directory / name
            information = path.lstat() if descriptor is None else os.stat(name, dir_fd=descriptor, follow_symlinks=False)
            if stat.S_ISDIR(information.st_mode) and not (descriptor is None and path.is_junction()):
                # rmtree unlinks links and junctions below without entering them.
                shutil.rmtree(path if descriptor is None else name, ignore_errors=True, dir_fd=descriptor)
            else:
                _unlink(directory, name, descriptor)


@contextlib.contextmanager
def _held(directory: Path) -> Iterator[int | None]:
    """Make sure that the checked directory is also the one that is changed.

    Windows refuses to rename or replace a directory, or any directory above it, while it is open
    without delete sharing. Elsewhere all work is relative to the opened directory itself.
    """
    if os.name != "nt":
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            yield descriptor
        finally:
            os.close(descriptor)
        return
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    list_directory, share_read_write, open_existing = 0x1, 0x3, 3
    backup_semantics_and_open_link_itself = 0x02000000 | 0x00200000
    handle = kernel.CreateFileW(str(directory), list_directory, share_read_write, None, open_existing,
                                backup_semantics_and_open_link_itself, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield None
    finally:
        kernel.CloseHandle(handle)
