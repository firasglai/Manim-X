from __future__ import annotations

import argparse
import json
from pathlib import Path

from renderer_agent.rendering import RenderController, RenderMode, RenderRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render one Manim scene in an isolated process.")
    parser.add_argument("--scene", type=Path, required=True, help="Path to a Python scene file.")
    parser.add_argument("--class-name", required=True, help="Manim Scene subclass to render.")
    parser.add_argument("--output-root", type=Path, required=True, help="Directory for isolated render jobs.")
    parser.add_argument("--mode", choices=[mode.value for mode in RenderMode], default=RenderMode.PREVIEW.value)
    parser.add_argument("--timeout", type=float, help="Override the mode timeout in seconds.")
    parser.add_argument("--job-id", help="Optional stable job identifier.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    request_args = {
        "scene_path": args.scene,
        "class_name": args.class_name,
        "output_root": args.output_root,
        "mode": RenderMode(args.mode),
        "timeout_seconds": args.timeout,
    }
    if args.job_id:
        request_args["job_id"] = args.job_id
    result = RenderController().render(RenderRequest(**request_args))
    print(json.dumps(result.to_dict(), separators=(",", ":")))
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
