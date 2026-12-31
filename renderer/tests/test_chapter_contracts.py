"""H6 storage contracts (Decision 0065): every project version, one owner per field."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from renderer_agent.jobs import parse_export_job, parse_sequence_preview_job
from renderer_agent.planning.sol import build_checkpoint_prompt, build_interview_prompt
from renderer_agent.planning.validation import _report, _schemas

ROOT = Path(__file__).parents[2]
CHAPTER, LESSON, EXERCISE = "chapter_" + "a" * 32, "lesson_" + "b" * 32, "exercise_" + "c" * 32
NOW = "2026-08-03T00:00:00.000Z"
SOURCE = {"schemaVersion": 1, "sourceId": "source_latex_" + "d" * 16, "citationId": "SRC_LATEX_" + "D" * 16, "title": "c.tex",
          "checksum": "d" * 64, "byteSize": 10, "lineCount": 2, "storedRelativePath": f"planning/approved-sources/{'d' * 64}.tex"}
TRACK = {"relativePath": "assets/audio/s.mp3", "contentHash": "e" * 64, "durationSeconds": 3, "offsetSeconds": 0}


def errors(value: dict, name: str = "project") -> list:
    schemas, registry = _schemas()
    return _report({"$ref": schemas[f"{name}.schema.json"]["$id"]}, registry, value)["errors"]


def scene(version: int | None = 2) -> dict:
    value = {"id": "scene_1", "title": "S", "className": "S", "codePath": "scenes/scene_1.py", "order": 0, "durationSeconds": None,
             "previewPath": None, "finalPath": None, "thumbnailPath": None, "currentCodeHash": "f" * 64, "lastRenderHash": None,
             "status": "modified", "createdAt": NOW, "updatedAt": NOW}
    return {**value, "schemaVersion": 2, "engineKind": "manim"} if version else value


def project(version: int) -> dict:
    value = {"schemaVersion": version, "id": "project_1", "title": "P", "createdAt": NOW, "updatedAt": NOW,
             "engine": {"name": "manimgx", "version": "0.22.0"}, "sceneOrder": ["scene_1"], "scenes": [scene(None if version == 1 else 2)],
             "renderSettings": {"aspectRatio": "16:9", "width": 1920, "height": 1080, "fps": 30, "backgroundColor": "#000000"}}
    if version > 1:
        value["defaultSceneEngine"] = "manim"
    if version == 3:
        value["chapters"] = [chapter()]
    return value


def chapter() -> dict:
    link = {"checksum": SOURCE["checksum"], "sectionId": "section_" + "1" * 16, "title": "Vitesse", "startLine": 1, "endLine": 2, "effectiveHash": "2" * 64}
    lesson = {"schemaVersion": 1, "lessonId": LESSON, "title": "Vitesse", "section": link, "sectionHistory": [link], "stale": None,
              "sceneOrder": ["scene_1"], "soundtrack": TRACK, "createdAt": NOW, "updatedAt": NOW}
    return {"schemaVersion": 1, "chapterId": CHAPTER, "title": "Énergie", "origin": "latex", "source": SOURCE,
            "planRef": {"revision": 1, "contentHash": "3" * 64},
            "sourceRevisions": [{"checksum": SOURCE["checksum"], "planRevision": 1, "planContentHash": "3" * 64, "approvedAt": NOW}],
            "activeEducationPackage": None, "lessons": [lesson],
            "items": [{"kind": "lesson", "id": LESSON}, {"kind": "exercise", "id": EXERCISE}], "createdAt": NOW, "updatedAt": NOW}


@pytest.mark.parametrize("version", [1, 2, 3])
def test_every_project_version_stays_valid(version):
    assert errors(project(version)) == []


def test_older_projects_keep_their_source_free_implicit_exercise_and_soundtrack_shape():
    value = {**project(2), "implicitChapter": {"exerciseIds": [EXERCISE]}, "soundtrack": TRACK}
    assert errors(value) == []
    assert errors({**value, "chapters": [chapter()]})


def test_chapters_replace_the_project_level_owners():
    assert errors({**project(3), "scenes": [], "sceneOrder": [], "chapters": []}) == []
    for field, content in (("implicitChapter", {"exerciseIds": [EXERCISE]}), ("soundtrack", TRACK)):
        assert errors({**project(3), field: content}), field
    for field in ("chapters", "defaultSceneEngine"):
        value = project(3)
        del value[field]
        assert errors(value), field
    assert errors({**project(3), "schemaVersion": 4})


def test_a_chapter_source_is_required_exactly_when_it_came_from_a_file():
    legacy = {**chapter(), "origin": "legacy", "source": None, "planRef": None, "sourceRevisions": []}
    assert errors(legacy, "chapter") == []
    for change in ({"source": None}, {"planRef": None}, {"sourceRevisions": []}, {"origin": "legacy"}, {"style": {}},
                   {"items": [{"kind": "scene", "id": "scene_1"}]}, {"items": [{"kind": "lesson", "id": EXERCISE}]}, {"chapterId": "implicit"}):
        assert errors({**chapter(), **change}, "chapter"), change


def test_a_task_names_its_chapter_and_lesson_with_permanent_ids_only():
    schemas, _ = _schemas()
    properties = schemas["scene-task.schema.json"]["properties"]
    assert properties["chapterId"]["pattern"] == "^chapter_[a-f0-9]{32}$"
    assert properties["lessonId"]["pattern"] == "^lesson_[a-f0-9]{32}$"
    assert not {"chapterId", "lessonId"} & set(schemas["scene-task.schema.json"]["required"])


def test_lesson_identity_reaches_export_and_preview_jobs(tmp_path: Path):
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes/scene_1.py").write_text("x = 1\n", encoding="utf-8")
    export = {"projectPath": str(tmp_path), "projectId": "p", "projectTitle": "Vitesse", "lessonId": LESSON,
              "scenes": [{"sceneId": "scene_1", "codePath": "scenes/scene_1.py", "className": "S"}],
              "renderSettings": {"width": 1280, "height": 720, "fps": 30}}
    preview = {"projectPath": str(tmp_path), "projectId": "p", "lessonId": LESSON, "scenes": [{"sceneId": "scene_1"}], "width": 854, "height": 480, "fps": 15}
    for parse, params in ((parse_export_job, export), (parse_sequence_preview_job, preview)):
        assert parse("r", params).lesson_id == LESSON
        assert parse("r", {key: value for key, value in params.items() if key != "lessonId"}).lesson_id is None
        for bad in ("../x", "lesson_1", 3):
            with pytest.raises(ValueError):
                parse("r", {**params, "lessonId": bad})


def test_the_planner_sees_lessons_only_when_the_project_has_chapters():
    params = {"projectId": "p", "runId": "r", "prompt": "Énergie", "planScope": "project", "checkpoint": "educational", "projectPath": str(ROOT)}
    def lesson(digit: str, line: int) -> dict:
        return {"lessonId": f"lesson_{digit * 32}", "title": "Exemples",
                "section": {"sectionId": f"section_{digit * 16}", "sourceChecksum": "c" * 64, "startLine": line, "endLine": line + 1}}

    first, second = lesson("1", 1), lesson("2", 3)
    context = {"title": "Énergie", "selectedLesson": None, "lessons": [{**item, "subsections": []} for item in (first, second)]}
    for build in (lambda value: build_checkpoint_prompt(value, "educational"), build_interview_prompt):
        plain = json.loads(build(copy.deepcopy(params)))
        assert "chapter" not in plain
        planned = json.loads(build({**copy.deepcopy(params), "chapterContext": context}))
        assert planned["chapter"] == context
        assert any("No act and no suggested scene may mix two lessons" in rule for rule in planned["rules"])
        scene = json.loads(build({**copy.deepcopy(params), "planScope": "scene", "chapterContext": {**context, "selectedLesson": second}}))
        # Both lessons are called "Exemples"; only the ID and the place tell the planner which one.
        assert scene["chapter"]["selectedLesson"] == second != first
        assert any("Teach only that lesson" in rule and "never identify a lesson by title alone" in rule for rule in scene["rules"])
