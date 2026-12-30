"""Fit staging may delete only directories it can prove it created. Every target has a sentinel."""
import json
import os
import shutil
import threading
from dataclasses import replace
from pathlib import Path

import pytest

from renderer_agent import fit_runtime, fit_staging
from renderer_agent.fit_staging import close_staging, open_staging
from renderer_agent.scene_fitting import FitFailure
from test_fit_runtime import SimulatedQueue, setup, simulated_cache_identity  # noqa: F401

OLD = (1, 1)


@pytest.fixture
def root(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    return project.resolve()


def sentinel(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "keep.txt").write_text("precious")
    return directory / "keep.txt"


def link(target, at, kind):
    if kind == "junction":
        if os.name != "nt":
            pytest.skip("junctions exist on Windows only")
        import _winapi
        _winapi.CreateJunction(str(target), str(at))
        return
    try:
        at.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"this account cannot create symbolic links: {exc}")


def age(path):
    os.utime(path, OLD)
    return path


def left_behind(root):
    """What a crashed fit leaves: an old directory with its record and some content."""
    staging = open_staging(root)
    sentinel(staging / "0" / "p")
    return age(staging)


def test_f2_unknown_old_directories_survive_whatever_they_are_called(root):
    area = root / ".cache/f"
    kept = [sentinel(area / name) for name in ("123456abcdef", "0123456789ab", "teacher-notes")]
    loose = area / "abcdefabcdef"
    loose.write_text("a file, not a directory")
    for path in (*area.iterdir(), loose):
        age(path)
    close_staging(open_staging(root))
    assert all(path.read_text() == "precious" for path in kept) and loose.is_file()


@pytest.mark.parametrize("change", [
    lambda record: record.update(name="0123456789ab"),
    lambda record: record.update(parent="C:/elsewhere/.cache/f"),
    lambda record: record.update(kind="something-else"),
    lambda record: record.pop("token"),
])
def test_f2_a_record_that_does_not_match_its_directory_protects_it(root, change):
    staging = open_staging(root)
    record = json.loads((staging / fit_staging.RECORD).read_text())
    change(record)
    (staging / fit_staging.RECORD).write_text(json.dumps(record))
    age(staging)
    close_staging(open_staging(root))
    assert staging.is_dir()


@pytest.mark.parametrize("text", ["", "[]", "not json", "\ud83d", "9" * 5000])
def test_f2_an_unreadable_record_protects_its_directory(root, text):
    staging = open_staging(root)
    (staging / fit_staging.RECORD).write_bytes(text.encode("utf-8", "surrogatepass"))
    age(staging)
    close_staging(open_staging(root))
    assert staging.is_dir()


def test_f2_a_copied_or_moved_staging_directory_is_unknown(root):
    copy = root / ".cache/f/aaaaaaaaaaaa"
    shutil.copytree(left_behind(root), copy)
    age(copy)
    close_staging(open_staging(root))
    assert copy.is_dir()


def test_f2_only_old_owned_staging_is_reclaimed(root):
    old, live = left_behind(root), open_staging(root)
    sentinel(live / "0")
    current = open_staging(root)
    assert not old.exists() and live.is_dir() and current.is_dir()
    close_staging(current)
    assert sorted((root / ".cache/f").iterdir()) == [live]


@pytest.mark.parametrize("kind", ["symlink", "junction"])
@pytest.mark.parametrize("redirected", [".cache", ".cache/f"])
def test_f2_a_redirected_cache_is_refused_and_its_target_untouched(root, tmp_path, kind, redirected):
    outside = tmp_path / "outside"
    keep = sentinel(outside / "0123456789ab")
    age(outside / "0123456789ab")
    if redirected == ".cache/f":
        (root / ".cache").mkdir()
    link(outside, root / redirected, kind)
    with pytest.raises(FitFailure, match="cache area"):
        open_staging(root)
    assert keep.read_text() == "precious"
    assert [path.name for path in outside.iterdir()] == ["0123456789ab"]


@pytest.mark.parametrize("kind", ["symlink", "junction"])
def test_f2_a_link_in_place_of_staging_never_leads_outside(root, tmp_path, kind):
    staging = left_behind(root)
    outside = tmp_path / "outside"
    shutil.copytree(staging, outside)
    keep = sentinel(outside)
    shutil.rmtree(staging)
    link(outside, staging, kind)
    age(outside)
    close_staging(open_staging(root))
    close_staging(staging)
    assert keep.read_text() == "precious" and (outside / fit_staging.RECORD).is_file()


@pytest.mark.parametrize("kind", ["symlink", "junction"])
def test_f2_links_inside_staging_are_removed_but_not_followed(root, tmp_path, kind):
    staging = left_behind(root)
    keep = sentinel(tmp_path / "outside")
    link(keep.parent, staging / "direct", kind)
    link(keep.parent, staging / "0/p/nested", kind)
    age(staging)
    close_staging(open_staging(root))
    assert not staging.exists()
    assert keep.read_text() == "precious"


@pytest.mark.parametrize("kind", ["symlink", "junction"])
def test_f2_broken_links_do_not_stop_a_fit(root, tmp_path, kind):
    gone = tmp_path / "gone"
    gone.mkdir()
    area = root / ".cache/f"
    area.mkdir(parents=True)
    link(gone, area / "0123456789ab", kind)
    gone.rmdir()
    assert open_staging(root).is_dir()
    assert os.path.lexists(area / "0123456789ab")


@pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
@pytest.mark.parametrize("method", ["lstat", "stat", "resolve", "read_bytes", "iterdir"])
def test_f2_vanished_or_unreadable_entries_do_not_stop_a_fit(root, monkeypatch, error, method):
    old = left_behind(root)
    original = getattr(Path, method)

    def broken(self, *args, **kwargs):
        if old.name in self.parts:
            raise error(13, "simulated")
        return original(self, *args, **kwargs)
    monkeypatch.setattr(Path, method, broken)
    staging = open_staging(root)
    monkeypatch.undo()
    assert staging.is_dir()


def test_f2_an_unlistable_cache_area_does_not_stop_a_fit(root, monkeypatch):
    def broken(self):
        raise PermissionError(13, "simulated")
    monkeypatch.setattr(Path, "iterdir", broken)
    assert open_staging(root).is_dir()


@pytest.mark.skipif(os.name != "nt", reason="uses a Windows file lock")
def test_f2_a_file_still_in_use_keeps_the_record_so_a_later_sweep_finishes(root):
    import msvcrt
    staging = left_behind(root)
    with open(staging / "0/p/keep.txt", "r+b") as held:
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        close_staging(open_staging(root))
        assert (staging / fit_staging.RECORD).is_file()
        msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)
    age(staging)
    close_staging(open_staging(root))
    assert not staging.exists()


@pytest.mark.parametrize("swapped", ["staging", "f", ".cache", "project"])
def test_f2_a_directory_swapped_during_deletion_never_exposes_other_data(root, tmp_path, monkeypatch, swapped):
    """Between the ownership check and the deletion another program redirects the path."""
    staging = left_behind(root)
    keep = sentinel(tmp_path / "outside" / "0" / "p")
    victim = {"staging": staging, "f": staging.parent, ".cache": root / ".cache", "project": root}[swapped]
    # The redirected path must lead to the outside directory under the same names.
    target = tmp_path / "outside"
    inner = staging.relative_to(victim)
    if inner.parts:
        target = tmp_path / "mirror"
        shutil.copytree(tmp_path / "outside", target / inner)
        keep = target / inner / "0/p/keep.txt"
    original, tried = fit_staging._delete_content, []

    def racing(directory, *arguments):
        if not tried:  # nested directories come through here as well
            try:
                os.rename(victim, tmp_path / "moved")
                link(target, victim, "junction" if os.name == "nt" else "symlink")
                tried.append("swapped")
            except OSError:
                tried.append("refused")
        original(directory, *arguments)
    monkeypatch.setattr(fit_staging, "_delete_content", racing)
    close_staging(staging)
    assert tried == ["refused" if os.name == "nt" else "swapped"]
    assert keep.read_text() == "precious"


@pytest.mark.parametrize("outcome", ["success", "failure", "cancelled"])
def test_f2_every_outcome_removes_only_the_current_staging_and_keeps_the_logs(tmp_path, monkeypatch, outcome):
    job, _, _ = setup(tmp_path)
    kept = sentinel(tmp_path / ".cache/f/123456abcdef")
    age(kept.parent)
    live = open_staging(tmp_path.resolve())

    class Queue(SimulatedQueue):
        def render_prospective(self, request, cancelled):
            result = super().render_prospective(request, cancelled)
            log = request.output_root / "stderr.log"
            log.write_text("why it failed")
            result = replace(result, stderr_path=str(log))
            if outcome == "cancelled":
                job.cancelled.set()
            return result
    frames = 90 if outcome == "failure" else 60
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames": frames, "durationSeconds": frames / 15, "fps": 15})
    if outcome == "success":
        fit_runtime.run_fit(job, Queue())
    else:
        with pytest.raises(FitFailure):
            fit_runtime.run_fit(job, Queue())
    assert sorted(path.name for path in (tmp_path / ".cache/f").iterdir()) == sorted([kept.parent.name, live.name])
    record = tmp_path / "planning/scene-fits/fit_example"
    if outcome == "failure":
        assert "one-frame" in (record / "attempts.json").read_text()
        assert (record / "attempt-0/stderr.log").read_text() == "why it failed"


def test_f2_parallel_fits_do_not_disturb_each_other(root):
    failures = []

    def one():
        try:
            for _ in range(10):
                staging = open_staging(root)
                sentinel(staging / "0")
                close_staging(staging)
                assert not staging.exists()
        except Exception as exc:  # noqa: BLE001 - reported below
            failures.append(exc)
    threads = [threading.Thread(target=one) for _ in range(4)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    assert failures == []


@pytest.mark.skipif(os.name != "nt", reason="elsewhere deletion works on opened directories")
@pytest.mark.parametrize("child", ["0", "0/p"])
@pytest.mark.parametrize("moment", ["before", "after"])
def test_c_a_nested_directory_swapped_during_deletion_never_exposes_other_data(root, tmp_path, monkeypatch, child, moment):
    """Another program replaces a nested directory by a junction just before or just after it is held."""
    import contextlib
    staging = left_behind(root)
    keep = sentinel(tmp_path / "outside" / ("p" if child == "0" else ""))
    victim, tried = staging / child, []

    def swap():
        if tried:
            return
        try:
            os.rename(victim, tmp_path / "moved")
            link(tmp_path / "outside", victim, "junction")
            tried.append("swapped")
        except OSError:
            tried.append("refused")
    held, walk = fit_staging._held, shutil._rmtree_unsafe

    @contextlib.contextmanager
    def racing_hold(directory):
        if Path(directory) == victim and moment == "before":
            swap()
        with held(directory) as descriptor:
            if Path(directory) == victim:
                swap()
            yield descriptor

    def racing_walk(path, *arguments):  # what an unprotected recursive deletion would go through
        swap()
        walk(path, *arguments)
    monkeypatch.setattr(fit_staging, "_held", racing_hold)
    monkeypatch.setattr(shutil, "_rmtree_unsafe", racing_walk)
    close_staging(staging)
    assert tried == ["swapped" if moment == "before" else "refused"]
    assert keep.read_text() == "precious"


@pytest.mark.skipif(os.name != "nt", reason="uses Windows sharing rules")
def test_c_a_nested_directory_that_cannot_be_held_is_left_in_place(root, monkeypatch):
    staging, held = left_behind(root), fit_staging._held

    def refusing(directory):
        if Path(directory).name == "p":
            raise PermissionError(13, "simulated")
        return held(directory)
    monkeypatch.setattr(fit_staging, "_held", refusing)
    close_staging(staging)
    assert (staging / "0/p/keep.txt").is_file() and (staging / fit_staging.RECORD).is_file()
    monkeypatch.undo()
    close_staging(staging)
    assert not staging.exists()
