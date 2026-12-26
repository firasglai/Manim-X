"""Frozen, data-only style preparation shared by cache and isolated renders."""
from pathlib import Path

from renderer_agent.planning.style_bindings import StyleBinding, scene_binding, stage_binding


class StyleBindingFailure(ValueError):
    pass


def prepare_style(scene_path: Path, job_root: Path | None = None) -> StyleBinding | None:
    try:
        binding = scene_binding(scene_path)
        if binding is not None and job_root is not None:
            stage_binding(binding, job_root)
        return binding
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise StyleBindingFailure(f"Frozen style binding integrity failure: {exc}") from exc
