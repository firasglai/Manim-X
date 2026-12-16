from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

# This test is the only one that drives a render all the way through the
# persistent agent, and it used to be opt-in behind EVS_RUN_MANIM_E2E=1. That is
# exactly where a defect hid: the pre-render gate imported ManimCE on the render
# worker, the host saw nothing but `progress`, and no suite that ran by default
# could notice. It now runs wherever the renderer extra is actually installed,
# which is the only place it could ever have run; EVS_SKIP_MANIM_E2E=1 opts out.
pytest.importorskip("manim", reason="the real render smoke test needs the renderer extra")

pytestmark = [
    pytest.mark.skipif(
        shutil.which("ffmpeg") is None,
        reason="the real render smoke test needs FFmpeg on PATH",
    ),
    pytest.mark.skipif(
        os.environ.get("EVS_SKIP_MANIM_E2E") == "1",
        reason="EVS_SKIP_MANIM_E2E=1 opted out of the real render smoke test",
    ),
]


def test_persistent_agent_renders_and_installs_preview(tmp_path: Path):
    project = tmp_path / "portable-project"
    for relative in ("scenes", "logs/render-jobs", "renders/previews", "renders/final", "thumbnails", "assets/images"):
        (project / relative).mkdir(parents=True, exist_ok=True)
    scene = project / "scenes" / "scene-smoke.py"
    scene.write_text("from manim import *\n\n\nclass GenScene(Scene):\n    def construct(self):\n        self.add(Text(\"New scene\"))\n        self.wait(1)\n", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-m", "renderer_agent"], cwd=Path(__file__).parents[1], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    assert process.stdin is not None and process.stdout is not None
    project_path = f"\\\\?\\{project}" if os.name == "nt" else str(project)
    request = {"id":"render-smoke","method":"renderScene","params":{"projectPath":project_path,"sceneId":"scene-smoke","codePath":"scenes/scene-smoke.py","className":"GenScene","mode":"preview","timeoutSeconds":60,"jobId":"job-smoke"}}
    process.stdin.write(json.dumps(request) + "\n"); process.stdin.flush()
    events = []
    deadline = time.time() + 90
    while time.time() < deadline:
        message = json.loads(process.stdout.readline()); events.append(message)
        if message.get("id") == "render-smoke" and message.get("event") in {"completed", "failed"}: break
    process.stdin.write(json.dumps({"id":"shutdown","method":"shutdown","params":{}}) + "\n"); process.stdin.flush(); process.wait(timeout=10)
    terminal = [item for item in events if item.get("id") == "render-smoke"][-1]
    assert terminal["event"] == "completed", terminal
    assert [item["event"] for item in events[:2]] == ["queued", "started"]
    assert Path(terminal["result"]["videoPath"]).is_file()
    assert Path(terminal["result"]["thumbnailPath"]).is_file()