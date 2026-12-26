from __future__ import annotations

import errno
import ast
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import IO, Mapping

from renderer_agent.engine_selection import (
    Engine,
    EngineSelectionError,
    engine_cli,
    require_engine,
)
from renderer_agent.rendering.models import RenderError, RenderRequest, RenderResult
from renderer_agent.rendering.validation import ValidationIssue, validate_scene_code
from renderer_agent.rendering.style_inputs import prepare_style, StyleBindingFailure
from renderer_agent.planning.style_bindings import StyleBinding, canonical, digest, resolve_tokens

_UNRESOLVED_BINDING = object()

SAFE_JOB_ID = re.compile(r"^[A-Za-z0-9_-]+$")

#: The ManimGX encoder settings this product renders with, stated explicitly rather than
#: left to the CLI's defaults. They are the *measured* 0.1.1 defaults, and freezing them is
#: what makes them safe to hash into the cache identity: an upstream default that changed
#: would otherwise silently change output while the key stayed equal.
GX_PRESET = "medium"
GX_CRF = "23"

#: The MP4 name the GX branch asks for and the only one it will accept back.
GX_OUTPUT_NAME = "scene.mp4"
PASSTHROUGH_ENVIRONMENT = {
    "APPDATA",
    "COMSPEC",
    "FONTCONFIG_FILE",
    "HOME",
    "LOCALAPPDATA",
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "TMPDIR",
    "USERPROFILE",
    "WINDIR",
}


class RenderController:
    """Run one Manim child process and expose cooperative cancellation."""

    def __init__(self) -> None:
        self._cancel_requested = threading.Event()
        self._process: subprocess.Popen[str] | None = None
        self._process_lock = threading.Lock()

    def cancel(self) -> bool:
        self._cancel_requested.set()
        with self._process_lock:
            process = self._process
        if process is None or process.poll() is not None:
            return False
        _terminate_process_tree(process)
        return True

    def render(self, request: RenderRequest) -> RenderResult:
        if request.engine_kind == "html":
            from renderer_agent.rendering.chromium import render_html
            return render_html(self, request)
        if request.engine_kind != "manim":
            raise ValueError("Unknown saved scene engine kind")
        started_at = time.monotonic()
        job_root = _create_job_directory(request)
        stdout_path = job_root / "stdout.log"
        stderr_path = job_root / "stderr.log"
        scene_copy = job_root / "scene.py"
        media_dir = job_root / "media"
        output_path = job_root / "output.mp4"

        # Resolved once, before any child starts and before any cache identity exists.
        # An unusable selection is a dependency failure, not a render failure: no scene
        # child runs, and no hash is computed, because a hash from a guessed engine would
        # be reusable and wrong.
        try:
            engine = require_engine()
        except EngineSelectionError as exc:
            details = str(exc)
            stdout_path.touch()
            stderr_path.write_text(details + chr(10), encoding="utf-8")
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    "MISSING_DEPENDENCY",
                    "The render engine selection is not usable.",
                    details,
                    build_render_evidence(
                        "MISSING_DEPENDENCY", details, phase="engine-selection"
                    ),
                ),
            )

        try:
            source = request.scene_path.resolve(strict=True)
            if not source.is_file():
                raise OSError(f"Scene path is not a file: {source}")
            code = source.read_text(encoding="utf-8")
            shutil.copy2(source, scene_copy)
            binding = prepare_style(source, job_root)
            render_hash = _render_hash(code, request, engine, binding=binding)
        except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
            details = str(exc)
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    "MISSING_ASSET",
                    "The scene source or frozen style binding could not be verified.",
                    details,
                    build_render_evidence("MISSING_ASSET", details, phase="style-binding" if isinstance(exc, StyleBindingFailure) else "source-load"),
                ),
            )

        issues = validate_scene_code(code, request.class_name)
        _write_request_record(job_root, request, issues)
        if issues:
            details = "\n".join(
                f"{issue.category}{f' at line {issue.line}' if issue.line else ''}: {issue.message}"
                for issue in issues
            )
            stdout_path.touch()
            stderr_path.write_text(details + "\n", encoding="utf-8")
            first = issues[0]
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    first.category,
                    first.message,
                    details,
                    build_render_evidence(
                        first.category,
                        details,
                        phase="static-validation",
                        code=code,
                        source_line=first.line,
                    ),
                ),
            )

        command = build_manim_command(request, scene_copy, media_dir, engine)
        environment = build_render_environment()
        # The probe runs before the media directory is created, because it
        # creates that whole chain itself on the way to the deepest file.
        too_long = _output_path_refused(job_root, request)
        if too_long is not None:
            stdout_path.touch()
            stderr_path.write_text(too_long + chr(10), encoding="utf-8")
            _cleanup_temporary_media(media_dir)
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    "OUTPUT_PATH_TOO_LONG",
                    "The render output path is too long for this system.",
                    too_long,
                    build_render_evidence("OUTPUT_PATH_TOO_LONG", too_long, phase="output-path"),
                ),
            )
        media_dir.mkdir(exist_ok=True)
        self._cancel_requested.clear()

        try:
            with stdout_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
                "w", encoding="utf-8"
            ) as stderr:
                process = _start_process(command, _manim_working_directory(job_root), environment, stdout, stderr)
                with self._process_lock:
                    self._process = process
                status = self._wait_for_process(process, request.effective_timeout_seconds)
        except OSError as exc:
            details = str(exc)
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    "MISSING_DEPENDENCY",
                    f"{engine.display_name} could not be started.",
                    details,
                    build_render_evidence("MISSING_DEPENDENCY", details, phase="startup"),
                ),
            )
        finally:
            with self._process_lock:
                self._process = None

        if status == "cancelled":
            _cleanup_temporary_media(media_dir)
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError("CANCELLED", "Rendering was cancelled."),
                status="cancelled",
            )
        if status == "timeout":
            _cleanup_temporary_media(media_dir)
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    "TIMEOUT",
                    f"Rendering exceeded the {request.effective_timeout_seconds:g}-second timeout.",
                    evidence=build_render_evidence(
                        "TIMEOUT",
                        "",
                        phase="render",
                        timeout_seconds=request.effective_timeout_seconds,
                    ),
                ),
            )
        if process.returncode != 0:
            details = _tail(stderr_path)
            # Both streams reach the classifier. ManimGX writes its failures to
            # stderr but its report to stdout, and a failure can leave context
            # on either; the job's own logs keep the full text of both.
            category = classify_render_error(details, _tail(stdout_path))
            _cleanup_temporary_media(media_dir)
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    category,
                    f"{engine.display_name} could not render the scene.",
                    details or None,
                    build_render_evidence(category, details, code=code),
                ),
            )

        generated_video = _find_generated_video(media_dir, engine)
        if generated_video is None:
            return _failure(
                request,
                started_at,
                stdout_path,
                stderr_path,
                RenderError(
                    "MANIM_RUNTIME_ERROR",
                    f"{engine.display_name} exited successfully without producing a usable MP4 file.",
                    evidence=build_render_evidence(
                        "MANIM_RUNTIME_ERROR",
                        f"{engine.display_name} exited successfully without producing a usable MP4 file.",
                        phase="output-validation",
                    ),
                ),
            )

        shutil.copy2(generated_video, output_path)
        _cleanup_temporary_media(media_dir)
        return RenderResult(
            job_id=request.job_id,
            status="completed",
            mode=request.mode.value,
            duration_ms=_elapsed_ms(started_at),
            video_path=str(output_path.resolve()),
            render_hash=render_hash,
            stdout_path=str(stdout_path.resolve()),
            stderr_path=str(stderr_path.resolve()),
        )

    def _wait_for_process(self, process: subprocess.Popen[str], timeout_seconds: float) -> str:
        deadline = time.monotonic() + timeout_seconds
        try:
            while process.poll() is None:
                if self._cancel_requested.is_set():
                    _terminate_process_tree(process)
                    return "cancelled"
                if time.monotonic() >= deadline:
                    _terminate_process_tree(process)
                    return "timeout"
                time.sleep(0.05)
        except KeyboardInterrupt:
            self._cancel_requested.set()
            _terminate_process_tree(process)
            return "cancelled"
        # `cancel()` terminates the child itself, so the loop can see it exit
        # before it sees the flag; that exit is the cancellation, not a failure.
        if self._cancel_requested.is_set():
            return "cancelled"
        return "completed"


# MAX_PATH, including the terminating NUL that Windows counts.
_WINDOWS_PATH_LIMIT = 260


def _refused_for_length(path: Path, exc: OSError) -> bool:
    """Whether a refusal is about the path's length rather than its contents.

    Windows reports an over-long path as `WinError 206`, but as `WinError 3`
    when the component it could not create is an intermediate one, so the error
    number alone is not enough. The length is consulted only after the system
    has already refused the exact file the render needs, which is why a system
    that accepts long paths is never refused a render it could have completed.
    """
    if getattr(exc, "winerror", None) == 206 or exc.errno == errno.ENAMETOOLONG:
        return True
    return os.name == "nt" and len(str(path)) >= _WINDOWS_PATH_LIMIT


def _output_path_refused(job_root: Path, request: RenderRequest) -> str | None:
    """Whether this system refuses the path the engine is about to write to.

    Manim writes each animation to
    ``media/videos/scene/<height>p<fps>/partial_movie_files/<Class>/uncached_00000.mp4``
    under the job root. On Windows a project folder deep enough to push that
    past MAX_PATH fails inside Manim's file writer, which reported it as an
    unbounded `FileNotFoundError` that was then classified as a missing asset.
    The length is not guessed: the exact file is created and removed, so a
    system that accepts long paths is never refused a render it could have
    completed.

    Returns the bounded detail text for the failure, or ``None`` when the path
    is usable.
    """
    preset = request.preset
    # The path as Manim resolves it: the child runs with the extended-length
    # prefix stripped from its working directory.
    probe = (
        _manim_working_directory(job_root)
        / "media"
        / "videos"
        / "scene"
        / f"{preset.height}p{preset.frame_rate}"
        / "partial_movie_files"
        / request.class_name
        / "uncached_00000.mp4"
    )
    try:
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_bytes(b"")
    except OSError as exc:
        if _refused_for_length(probe, exc):
            return (
                f"Manim writes each animation to {probe}, which is "
                f"{len(str(probe))} characters and longer than this system accepts "
                f"({type(exc).__name__}: {exc.strerror or exc}). Move the project to a "
                "shorter path and render again."
            )
        # Any other refusal is not this failure; let the render report it.
        return None
    else:
        probe.unlink(missing_ok=True)
    return None

def build_manim_command(
    request: RenderRequest,
    scene_path: Path,
    media_dir: Path,
    engine: Engine | None = None,
) -> list[str]:
    """The argument array for one render, for whichever engine the host selected.

    Two explicit branches, not a translation layer: the engines' flags do not correspond.
    ManimGX has no quality presets, no media directory and no caching or progress flags,
    and passing CE's would simply fail. `engine` defaults to the host's verified selection;
    tests pass it directly.

    Always an argument array, never a shell string, so a path containing a space, an accent
    or a quote is an argument rather than syntax.
    """
    engine = engine or require_engine()
    if engine.identifier == "manimgx":
        return _build_manimgx_command(request, scene_path, media_dir, engine)
    return _build_manim_ce_command(request, scene_path, media_dir)


def _build_manimgx_command(
    request: RenderRequest,
    scene_path: Path,
    media_dir: Path,
    engine: Engine,
) -> list[str]:
    """`manimgx render scene.py Class -r WxH --fps N -o scene.mp4 --preset medium --crf 23`.

    The executable is resolved from the interpreter's own environment, never from a
    machine-global `PATH`: the environment the host verified is the one whose engine must
    run, and `PATH` could answer with a different version entirely.

    ManimGX writes beside the scene file rather than into a media tree, so the copied scene
    and its MP4 both live in the job directory and the output is one known name.
    """
    cli = engine_cli(engine)
    if cli is None:
        raise FileNotFoundError(
            f"The selected {engine.display_name} environment has no {engine.cli_name} "
            "executable. Repair the runtime from setup."
        )
    preset = request.preset
    # Relative, like the CE branch, and for a related reason: the job directory is the
    # child's cwd, so a relative argument avoids handing the CLI a Windows path to
    # misinterpret at all.
    scene_argument = os.path.relpath(scene_path, start=media_dir.parent)
    return [
        strip_windows_extended_prefix(cli),
        "render",
        scene_argument,
        request.class_name,
        "-r",
        f"{preset.width}x{preset.height}",
        "--fps",
        str(preset.frame_rate),
        "-o",
        GX_OUTPUT_NAME,
        "--preset",
        GX_PRESET,
        "--crf",
        GX_CRF,
    ]


def _build_manim_ce_command(
    request: RenderRequest, scene_path: Path, media_dir: Path
) -> list[str]:
    """The existing, working Manim CE branch, unchanged.

    Kept for a verified CE fallback. Nothing here tries the other engine when a job fails:
    that would change the engine semantics underneath a result and corrupt the cache
    identity the result is stored against.
    """
    preset = request.preset
    # Manim 0.22.0 turns the supplied scene path into a regular-expression
    # module filter. An absolute Windows path therefore fails on escapes such
    # as ``\C`` before the scene is imported. The copied scene and media folder
    # share the isolated job root used as the child process cwd, so a relative
    # scene argument is both sufficient and portable.
    scene_argument = os.path.relpath(scene_path, start=media_dir.parent)
    return [
        sys.executable,
        "-m",
        "manim",
        scene_argument,
        request.class_name,
        "--format=mp4",
        "--media_dir",
        os.path.relpath(media_dir, start=media_dir.parent),
        "--output_file",
        "scene",
        "--resolution",
        f"{preset.width},{preset.height}",
        "--frame_rate",
        str(preset.frame_rate),
        "--disable_caching",
        "--progress_bar",
        "none",
    ]


def strip_windows_extended_prefix(value: Path | str) -> str:
    r"""Drop ``\\?\`` so Chocolatey/ShimGen and Manim see a normal Windows path."""
    text = str(value)
    if os.name == "nt":
        if text.startswith("\\\\?\\UNC\\"):
            return "\\\\" + text[8:]
        if text.startswith("\\\\?\\"):
            return text[4:]
    return text


def _manim_working_directory(job_root: Path) -> Path:
    r"""Return a normal Windows path so Manim does not regex-parse ``\\?\C:``."""
    return Path(strip_windows_extended_prefix(job_root))


def build_render_environment(source: Mapping[str, str] | None = None) -> dict[str, str]:
    source = os.environ if source is None else source
    environment = {key: value for key, value in source.items() if key.upper() in PASSTHROUGH_ENVIRONMENT}
    # Set after the passthrough copy, so a hostile parent value cannot win. ManimGX
    # writes non-ASCII, and on Windows a child without PYTHONUTF8 produces mojibake —
    # which, from the agent, would corrupt the strict-UTF-8 JSONL stream.
    environment["PYTHONUTF8"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["PYTHONUNBUFFERED"] = "1"
    return environment


def classify_render_error(stderr: str, stdout: str = "") -> str:
    """The RE-09 category for a failed render, from both of the child's streams.

    **Both streams**, because the engines differ in where they write. Every
    ManimGX failure measured on 0.1.1 arrives on stderr, but its *success*
    report — the output line, the storyboard path and the layout summary — goes
    to stdout, and a failure can carry context there too. Reading only stderr
    would throw that away.

    Order matters, and it is not alphabetical. The narrow, measured signatures
    come before the broad ones, because a ManimGX traceback for a missing asset
    contains both the asset error *and* a frame line that would otherwise read as
    a generic Python failure.

    Measured ManimGX signatures, 2026-10-23, retained as fixtures under
    `renderer/tests/fixtures/render_errors/`:

    | failure | signature | exit |
    |---|---|---|
    | unknown scene class | ``error: <file> has no scene '<name>'`` | 2 |
    | runtime error in `construct` | ``<file>:<line>: in construct`` then ``ValueError: …`` | 1 |
    | missing asset | ends ``FileNotFoundError: [Errno 2] …`` | 1 |
    | typesetting | ``TypstError: error: unknown command: …`` | 1 |

    Two of those are new shapes rather than new categories. ManimGX prints an
    abbreviated frame list, `file:line: in function`, and **never the word
    `Traceback`** that the previous rule keyed on — so a ManimGX runtime error
    used to fall through to the generic category. And ManimGX typesets through
    Typst, not LaTeX, so a typesetting failure says `TypstError` and matched no
    rule at all.
    """
    lowered = f"{stderr}\n{stdout}".lower()

    # By error number rather than by message: the operating system's description
    # of it is localized.
    if "winerror 206" in lowered or "enametoolong" in lowered or "errno 36" in lowered:
        return "OUTPUT_PATH_TOO_LONG"
    # Before anything else that mentions a file: the engine refused the request
    # outright rather than failing inside a scene.
    if "has no scene" in lowered:
        return "SCENE_CLASS_NOT_FOUND"
    # Typesetting. ManimGX uses Typst and needs no LaTeX installation, so this
    # category must never carry a "install a LaTeX distribution" remedy on that
    # path; the category name is RE-09's existing one for typesetting failures.
    if "typsterror" in lowered:
        return "LATEX_ERROR"
    if "latex error" in lowered or "latex compilation error" in lowered or "tex error" in lowered:
        return "LATEX_ERROR"
    if (
        "no module named 'manim'" in lowered
        or "no module named 'manimgx'" in lowered
        or "'manim' is not recognized" in lowered
        or "'manimgx' is not recognized" in lowered
    ):
        return "MISSING_DEPENDENCY"
    if "syntaxerror" in lowered:
        return "SYNTAX_ERROR"
    # Before the Python-failure rules: a missing asset arrives *as* a Python
    # exception, and the asset is the actionable part.
    if "filenotfounderror" in lowered or "no such file or directory" in lowered:
        return "MISSING_ASSET"
    if "ffmpeg" in lowered:
        return "FFMPEG_ERROR"
    # Manim CE prints a real traceback; ManimGX prints `file:line: in function`
    # frames and an exception line, with no `Traceback` header.
    if "traceback" in lowered or _looks_like_engine_traceback(stderr):
        return "PYTHON_RUNTIME_ERROR"
    return "MANIM_RUNTIME_ERROR"


#: A ManimGX frame line: `missing_asset.py:6: in construct`.
_ENGINE_FRAME = re.compile(r"^\s*\S+:\d+: in \S+", re.MULTILINE)
#: A trailing exception line: `ValueError: deliberate failure`.
_EXCEPTION_LINE = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Interrupt):", re.MULTILINE)


def _looks_like_engine_traceback(text: str) -> bool:
    """ManimGX's abbreviated traceback, which carries no `Traceback` header.

    Both halves are required. A frame line alone can appear in ordinary
    diagnostic chatter, and an exception-shaped line alone is too loose a match
    to call a Python failure.
    """
    return bool(_ENGINE_FRAME.search(text)) and bool(_EXCEPTION_LINE.search(text))


def build_render_evidence(
    category: str,
    details: str,
    *,
    phase: str | None = None,
    code: str | None = None,
    source_line: int | None = None,
    timeout_seconds: float | None = None,
) -> dict[str, object]:
    """Extract bounded, stable evidence for reviewed repair prompts."""
    traceback_matches = list(re.finditer(r'File "([^"]+)", line (\d+)', details))
    if source_line is None and traceback_matches:
        preferred = [match for match in traceback_matches if Path(match.group(1)).name == "scene.py"]
        match = (preferred or traceback_matches)[-1]
        source_line = int(match.group(2))
    exception_type = None
    exception_message = None
    for line in reversed(details.splitlines()):
        match = re.match(r"\s*([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception)):\s*(.*)", line)
        if match:
            exception_type = match.group(1).rsplit(".", 1)[-1]
            exception_message = match.group(2).strip()[:500]
            break
    resolved_phase = phase or {
        "LATEX_ERROR": "latex",
        "FFMPEG_ERROR": "encoding",
        "SYNTAX_ERROR": "import",
        "MISSING_ASSET": "asset-load",
        "MISSING_DEPENDENCY": "startup",
        "OUTPUT_PATH_TOO_LONG": "output-path",
        "TIMEOUT": "render",
    }.get(category, "scene-execution")
    normalized = re.sub(r'File "[^"]+"', 'File "<path>"', details)
    normalized = re.sub(r"line \d+", "line <n>", normalized)
    normalized = re.sub(r"0x[0-9a-fA-F]+", "<addr>", normalized)
    fingerprint_input = "|".join(
        [category, exception_type or "", exception_message or "", normalized[-2000:]]
    )
    evidence: dict[str, object] = {
        "schemaVersion": 1,
        "phase": resolved_phase,
        "fingerprint": hashlib.sha256(fingerprint_input.encode("utf-8")).hexdigest(),
    }
    if exception_type:
        evidence["exceptionType"] = exception_type
    if exception_message:
        evidence["exceptionMessage"] = exception_message
    if source_line is not None:
        evidence["sourceLine"] = source_line
        if code:
            lines = code.splitlines()
            if 1 <= source_line <= len(lines):
                evidence["sourceExcerpt"] = lines[source_line - 1].strip()[:500]
    if timeout_seconds is not None:
        evidence["timeoutSeconds"] = timeout_seconds
    return evidence


def _create_job_directory(request: RenderRequest) -> Path:
    if not SAFE_JOB_ID.fullmatch(request.job_id):
        raise ValueError("job_id may contain only letters, digits, underscores, and hyphens.")
    output_root = request.output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    job_root = output_root / request.job_id
    job_root.mkdir(exist_ok=False)
    return job_root


def _write_request_record(job_root: Path, request: RenderRequest, issues: list[ValidationIssue]) -> None:
    payload = {
        "jobId": request.job_id,
        "scenePath": str(request.scene_path.resolve()),
        "className": request.class_name,
        "mode": request.mode.value,
        "timeoutSeconds": request.effective_timeout_seconds,
        "validationIssues": [
            {"category": issue.category, "message": issue.message, "line": issue.line} for issue in issues
        ],
    }
    (job_root / "request.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _start_process(
    command: list[str],
    cwd: Path,
    environment: Mapping[str, str],
    stdout: IO[str],
    stderr: IO[str],
) -> subprocess.Popen[str]:
    kwargs: dict[str, object] = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(
        command,
        cwd=cwd,
        env=dict(environment),
        stdin=subprocess.DEVNULL,
        stdout=stdout,
        stderr=stderr,
        text=True,
        shell=False,
        **kwargs,
    )


def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            text=True,
            # taskkill prints in the console code page (e.g. cp850), but the host forces
            # PYTHONUTF8=1, so strict UTF-8 decoding would raise in the reader thread.
            encoding="utf-8",
            errors="replace",
            check=False,
            shell=False,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        # `cancel()` and the wait loop can both get here. When the other one has
        # already ended the child, macOS answers EPERM rather than ESRCH for the
        # group of a dead leader. A genuine refusal still ends in kill() below.
        except (ProcessLookupError, PermissionError):
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _find_generated_video(media_dir: Path, engine: Engine | None = None) -> Path | None:
    """The video this render produced, or `None`.

    For ManimGX this is the one exact path the command asked for, beside the copied scene
    in the job directory — deliberately *not* "the newest MP4 anywhere underneath". A
    recursive newest-wins search can succeed on a file this run never wrote: a leftover
    from a previous attempt, or anything else that happens to sit in the tree. The CE
    branch keeps the recursive search, because CE writes into a nested media tree whose
    exact leaf name depends on its own quality folders.

    Containment is checked canonically, so a symlink pointing out of the job directory
    cannot make an unrelated file look like this job's output.
    """
    engine = engine or require_engine()
    if engine.identifier == "manimgx":
        return _owned_output(media_dir.parent / GX_OUTPUT_NAME, media_dir.parent)
    videos = list(media_dir.rglob("*.mp4"))
    return max(videos, key=lambda path: path.stat().st_mtime_ns) if videos else None


def _owned_output(expected: Path, job_root: Path) -> Path | None:
    """`expected`, but only if it exists, has content and is really inside `job_root`."""
    try:
        resolved = expected.resolve(strict=True)
        owner = job_root.resolve(strict=True)
    except OSError:
        return None
    if not resolved.is_file() or owner not in resolved.parents:
        return None
    # An empty file is a failed render that happened to create its output, not a video.
    try:
        if resolved.stat().st_size == 0:
            return None
    except OSError:
        return None
    return resolved


def _cleanup_temporary_media(media_dir: Path) -> None:
    if media_dir.is_dir():
        shutil.rmtree(media_dir, ignore_errors=True)


def _render_hash(code: str, request: RenderRequest, engine: Engine | None = None, *, binding: StyleBinding | None | object = _UNRESOLVED_BINDING) -> str:
    """The cache identity: everything that can change the bytes of the output.

    **Engine identity is part of it, not just a version string.** ManimGX 0.1.1 and
    ManimCE 0.22.0 render the same source differently, so a key that distinguished them
    only by version — or not at all, as the previous `manimVersion` key did — would serve
    one engine's video for the other engine's request.

    The encoder settings are hashed because they are real inputs to the output, and they
    are the explicit frozen values rather than "whatever the CLI defaults to", so an
    upstream default change cannot alter the output while the key stays equal.

    There is deliberately no `missing` fallback. An unresolvable engine raises instead: a
    shared `missing` identity would let two different unresolved runtimes collide on one
    key, and a cache entry written under it would be reused for something it never
    rendered.
    """
    if request.engine_kind == "html":
        from renderer_agent.rendering.chromium import compute_html_hash
        return compute_html_hash(code, request)
    engine = engine or require_engine()
    if binding is _UNRESOLVED_BINDING:
        binding = prepare_style(request.scene_path)
    assert binding is None or isinstance(binding, StyleBinding)
    preset = request.preset
    payload = {
        "code": code,
        "className": request.class_name,
        "mode": request.mode.value,
        "width": preset.width,
        "height": preset.height,
        "frameRate": preset.frame_rate,
        "engineId": engine.identifier,
        "engineVersion": engine.version,
        "assets": _asset_metadata(request.scene_path, binding, code),
        "styleBinding": binding.identity if binding else "unbound-v1",
    }
    if engine.identifier == "manimgx":
        # Only where they are actually passed: adding them unconditionally would change
        # every CE key for a setting CE never receives.
        payload["encoderPreset"] = GX_PRESET
        payload["encoderCrf"] = GX_CRF
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def compute_render_hash(
    code: str, request: RenderRequest, engine: Engine | None = None
) -> str:
    """Stable cache key for saved code, render settings, the engine and project assets."""
    return _render_hash(code, request, engine)


def _asset_metadata(scene_path: Path, binding: StyleBinding | None = None, code: str = "") -> list[dict[str, object]]:
    project_root = scene_path.parent.parent
    assets = project_root / "assets"
    if not assets.is_dir():
        return []
    values: list[dict[str, object]] = []
    frozen_assets = set(binding.assets) if binding else set()
    style_assets: set[str] = set()
    if binding:
        # Font/background files can be shared with retained style revisions outside
        # preset package folders. Classify only verified application-owned approvals;
        # malformed unrelated revisions neither supply inputs nor block this scene.
        revisions = project_root / "planning/project-style/revisions"
        for revision in revisions.glob("*/*.json"):
            try:
                if not revision.resolve().is_relative_to(project_root.resolve()):
                    continue
                style = json.loads(revision.read_text(encoding="utf-8-sig"))
                if (style.get("artifactType") == "style-charter" and style.get("status") == "approved"
                        and digest(canonical(style["content"])) == style.get("contentHash")):
                    style_assets.update(asset["path"] for asset in resolve_tokens(style["content"])["assets"])
            except (OSError, ValueError, KeyError, TypeError):
                continue
    try:
        tree = ast.parse(code)
        asset_literals = [node.value for node in ast.walk(tree)
                          if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith("assets")]
        asset_names = {alias.asname or alias.name for node in ast.walk(tree)
                       if isinstance(node, ast.ImportFrom) and node.module == "evs_style"
                       for alias in node.names if alias.name == "ASSETS"}
        assigned = {target.id: node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                    for target in node.targets if isinstance(target, ast.Name)}

        def known_path(node: ast.AST, seen: frozenset[str] = frozenset()) -> bool:
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                return True
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in asset_names:
                return True
            if isinstance(node, ast.Name) and node.id in assigned and node.id not in seen:
                return known_path(assigned[node.id], seen | {node.id})
            return False

        # Hand edits can use computed paths. If a resource consumer's input cannot
        # be tied to a literal or frozen ASSETS lookup, retain the original broad
        # metadata inputs rather than guessing which package it might read.
        consumers = {"ImageMobject", "SVGMobject", "register_font", "open", "load", "read_text", "read_bytes"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
                if name in consumers and (not node.args or not known_path(node.args[0])):
                    asset_literals.append("assets")
            if isinstance(node, ast.Assign) and any(isinstance(target, ast.Attribute) and target.attr == "background_image" for target in node.targets) and not known_path(node.value):
                asset_literals.append("assets")
    except SyntaxError:
        asset_literals = ["assets"]  # Static rejection remains authoritative; never narrow uncertain inputs.
    for path in sorted(item for item in assets.rglob("*") if item.is_file()):
        relative = path.relative_to(project_root).as_posix()
        # Preset packages are installed content-addressed and retained across style
        # activation. Only the frozen package (or an explicit source reference) is
        # effective input for this bound scene. Keep all ordinary project asset inputs.
        if (binding and (relative.startswith("assets/images/presets/") or relative in style_assets) and relative not in frozen_assets
                and not any(relative.startswith(literal) for literal in asset_literals)):
            continue
        stat = path.stat()
        values.append({"path": path.relative_to(project_root).as_posix(), "size": stat.st_size, "modifiedNs": stat.st_mtime_ns})
    return values

def _tail(path: Path, limit: int = 16_000) -> str:
    try:
        value = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return value[-limit:].strip()


def _elapsed_ms(started_at: float) -> int:
    return round((time.monotonic() - started_at) * 1000)


def _failure(
    request: RenderRequest,
    started_at: float,
    stdout_path: Path,
    stderr_path: Path,
    error: RenderError,
    status: str = "failed",
) -> RenderResult:
    stdout_path.touch(exist_ok=True)
    stderr_path.touch(exist_ok=True)
    return RenderResult(
        job_id=request.job_id,
        status=status,
        mode=request.mode.value,
        duration_ms=_elapsed_ms(started_at),
        video_path=None,
        render_hash=None,
        stdout_path=str(stdout_path.resolve()),
        stderr_path=str(stderr_path.resolve()),
        error=error,
    )
