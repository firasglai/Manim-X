"""A lesson export measures its final clips like a project export. Rendering is simulated, FFmpeg is real."""
import shutil
from pathlib import Path

import pytest
from test_fit_export import color_at, export, export_clips, picture_runs

from renderer_agent.jobs import RenderJobManager, probe_media_duration_ms

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")
LESSON = "lesson_" + "a" * 32


@pytest.fixture(autouse=True)
def lesson_requests(monkeypatch):
    """Send the export as the host does for one lesson of a chapter."""
    submit = RenderJobManager.submit_export
    monkeypatch.setattr(RenderJobManager, "submit_export",
                        lambda self, request, params: submit(self, request, {**params, "lessonId": LESSON}))


@pytest.mark.parametrize("soundtrack", [False, True])
@pytest.mark.parametrize("seconds", [3, 4])
def test_final_clips_fill_the_slots_of_the_lesson(tmp_path, monkeypatch, soundtrack, seconds):
    # Four seconds fill the slot exactly; three seconds hold the last frame until the next slot.
    message, _ = export(tmp_path, monkeypatch, seconds, soundtrack)
    assert message["event"] == "completed", message
    result = message["result"]["export"]
    assert result["lessonId"] == LESSON
    assert ("soundtrackContentHash" in result) is soundtrack
    video = Path(result["path"])
    assert probe_media_duration_ms(video) == pytest.approx(8000, abs=60)
    assert [color_at(video, at) for at in (0.5, 3.9, 4.1, 7.5)] == ["red", "red", "blue", "blue"]


@pytest.mark.parametrize("soundtrack", [False, True])
@pytest.mark.parametrize("seconds,fit,reason", [(4.5, None, "longer than its sequence slot"), (3, {}, "fitted")])
def test_a_wrong_final_clip_stops_the_lesson_export(tmp_path, monkeypatch, soundtrack, seconds, fit, reason):
    message, project = export(tmp_path, monkeypatch, seconds, soundtrack, fit)
    assert message["event"] == "failed", message
    assert reason in message["error"]["message"]
    assert not list((project / "exports").glob("*.mp4"))


@pytest.mark.parametrize("short", [1, 2])
def test_short_final_clips_do_not_move_later_scenes_of_the_lesson(tmp_path, monkeypatch, short):
    clips = [(("red", "blue")[index % 2], 60 - short, 2 * index) for index in range(4)]
    runs, frames = picture_runs(export_clips(tmp_path, monkeypatch, 30, clips))
    assert runs == [(color, start * 30) for color, _, start in clips]
    assert frames == 240


def test_a_late_first_scene_and_a_gap_stay_in_the_lesson(tmp_path, monkeypatch):
    runs, frames = picture_runs(export_clips(tmp_path, monkeypatch, 30, [("red", 60, 1), ("blue", 60, 4)]))
    assert runs == [("black", 0), ("red", 30), ("black", 90), ("blue", 120)] and frames == 180
