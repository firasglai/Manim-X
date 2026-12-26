"""Time GX ports of the two H0 corpus scenes; keep source fixtures unchanged."""

import argparse
import json
import platform
import subprocess
import time
from pathlib import Path


def render(gx, scene, class_name, resolution, fps, video):
    if video.exists():
        raise FileExistsError(video)
    started = time.perf_counter()
    subprocess.run([gx, "render", scene, class_name, "-r", resolution, "--fps", str(fps),
                    "-o", video, "--preset", "medium", "--crf", "23"], check=True, timeout=300)
    elapsed = time.perf_counter() - started
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration", "-of", "json", video,
    ], text=True, timeout=30)
    stream, = json.loads(probe)["streams"]
    width, height = (int(value) for value in resolution.split("x"))
    if (stream["codec_name"], stream["width"], stream["height"], stream["r_frame_rate"]) != (
        "h264", width, height, f"{fps}/1"
    ):
        raise RuntimeError(f"Unexpected MP4 stream: {stream}")
    return {"wall_s": round(elapsed, 3), "stream": stream}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manimgx", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--html-reports", type=Path, help="Directory of same-host H0 preview and final reports")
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
    for chapter, stem, class_name in (
        ("ch01", "equation_reveal", "EquationReveal"),
        ("ch02", "circle_transformation", "CircleTransformation"),
    ):
        scene = args.out / f"{stem}.py"
        source = (corpus / scene.name).read_text(encoding="utf-8")
        original_import = "from manim import *"
        if not source.startswith(original_import + "\n"):
            raise ValueError(f"{scene.name}: review port for the current corpus source")
        source = source.replace(original_import, "from manimgx import *", 1)
        modes = report["scenes"][stem] = {}
        for mode, resolution, fps, capture in (
            ("preview", "854x480", 15, "480p15-cdp-png-j4"),
            ("final", "1920x1080", 30, "1080p30-cdp-png-j6"),
        ):
            runs = modes[mode] = []
            scene.write_text(source, encoding="utf-8")
            target = None
            if args.html_reports:
                comparison = args.html_reports / f"h0-chromium-{capture}.json"
                html_report = json.loads(comparison.read_text(encoding="utf-8"))
                if html_report["machine"]["os"] != report["os"]:
                    raise ValueError("HTML report must come from the benchmark host")
                html = html_report["scenes"][chapter]
                stream = html["stream"]
                html_format = f'{stream["width"]}x{stream["height"]}', stream["r_frame_rate"]
                if html_format != (resolution, f"{fps}/1") or int(stream["nb_read_frames"]) != html["frames"]:
                    raise ValueError(f"{comparison.name}: invalid {chapter} render format or frame count")
                target = html["frames"] / fps
                if target <= 0 or not source.endswith("        self.wait(1)\n"):
                    raise ValueError(f"{stem}: invalid target or changed closing hold")
                closing_hold = 1.0
                shorter_hold = longer_hold = None
                for trial in range(1, 11):
                    calibration = render(gx, scene, class_name, resolution, fps,
                                         args.out / f"{stem}-{mode}-calibration-{trial}.mp4")
                    delta = target - float(calibration["stream"]["duration"])
                    if abs(delta) < 0.5 / fps:
                        break
                    if delta > 0:
                        shorter_hold = closing_hold
                    else:
                        longer_hold = closing_hold
                    next_hold = closing_hold + round(delta * fps) / fps
                    if shorter_hold is not None and longer_hold is not None and not (
                        shorter_hold < next_hold < longer_hold
                    ):
                        next_hold = (shorter_hold + longer_hold) / 2
                    closing_hold = next_hold
                    if closing_hold <= 0:
                        raise RuntimeError(f"{stem}: cannot match duration using the closing hold")
                    scene.write_text(source.removesuffix("self.wait(1)\n") +
                                     f"self.wait({closing_hold:.9f})\n", encoding="utf-8")
                else:
                    raise RuntimeError(f"{stem}: failed to match {target:.3f}s at {fps} FPS")
                report.setdefault("comparison", {}).setdefault(stem, {})[mode] = {
                    "html_target_s": target, "html_wall_s": html["render_s"],
                    "html_report": comparison.name, "closing_hold_s": closing_hold,
                }
            for attempt in range(1, args.repeats + 1):
                video = args.out / f"{stem}-{mode}-{attempt}.mp4"
                measured = render(gx, scene, class_name, resolution, fps, video)
                if target is not None and abs(float(measured["stream"]["duration"]) - target) >= 0.5 / fps:
                    raise RuntimeError(f"{video.name}: output duration diverged from calibration")
                runs.append(measured)
    (args.out / "gx-benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
