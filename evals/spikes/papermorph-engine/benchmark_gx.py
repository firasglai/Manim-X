"""Time GX ports of the two H0 corpus scenes; keep source fixtures unchanged."""

import argparse
import json
import platform
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manimgx", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")

    args.out.mkdir(parents=True, exist_ok=True)
    gx = args.manimgx.resolve()
    report = {
        "os": platform.platform(),
        "machine": platform.machine(),
        "manimgx": subprocess.check_output([gx, "--version"], text=True).strip(),
        "scenes": {},
    }
    corpus = Path(__file__).resolve().parents[3] / "renderer/tests/fixtures/static_gate/corpus"
    for stem, class_name in (
        ("equation_reveal", "EquationReveal"),
        ("circle_transformation", "CircleTransformation"),
    ):
        scene = args.out / f"{stem}.py"
        source = (corpus / scene.name).read_text(encoding="utf-8")
        original_import = "from manim import *"
        if not source.startswith(original_import + "\n"):
            raise ValueError(f"{scene.name}: review port for the current corpus source")
        scene.write_text(source.replace(original_import, "from manimgx import *", 1), encoding="utf-8")
        modes = report["scenes"][stem] = {}
        for mode, resolution, fps in (("preview", "854x480", "15"), ("final", "1920x1080", "30")):
            runs = modes[mode] = []
            for attempt in range(1, args.repeats + 1):
                video = args.out / f"{stem}-{mode}-{attempt}.mp4"
                if video.exists():
                    raise FileExistsError(video)
                started = time.perf_counter()
                subprocess.run([gx, "render", scene, class_name, "-r", resolution, "--fps", fps,
                                "-o", video, "--preset", "medium", "--crf", "23"], check=True, timeout=300)
                elapsed = time.perf_counter() - started
                probe = subprocess.check_output([
                    "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                    "stream=codec_name,width,height,r_frame_rate,nb_frames,duration", "-of", "json", video,
                ], text=True, timeout=30)
                stream, = json.loads(probe)["streams"]
                width, height = (int(value) for value in resolution.split("x"))
                if (stream["width"], stream["height"], stream["r_frame_rate"]) != (width, height, f"{fps}/1"):
                    raise RuntimeError(f"Unexpected MP4 stream: {stream}")
                runs.append({"wall_s": round(elapsed, 3), "stream": stream})
    (args.out / "gx-benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
