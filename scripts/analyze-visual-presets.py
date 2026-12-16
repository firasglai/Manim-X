"""Offline evidence extraction for the two user-provided visual references.

Uses installed ffmpeg/ffprobe, Pillow and numpy. Never imports a render engine,
executes reference code, uploads media or changes the application runtime.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import subprocess
from collections import Counter

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def frame(source, seconds, width=None):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(seconds), "-i", str(source), "-frames:v", "1"]
    if width:
        cmd += ["-vf", f"scale={width}:-1"]
    return Image.open(io.BytesIO(subprocess.check_output(cmd + ["-f", "image2pipe", "-vcodec", "png", "-"]))).convert("RGB")


def sheet(images, path, cols=4, width=384):
    height = round(width * 9 / 16)
    board = Image.new("RGB", (cols * width, ((len(images) + cols - 1) // cols) * (height + 24)), "#252525")
    draw = ImageDraw.Draw(board)
    for i, (label, img) in enumerate(images):
        x, y = i % cols * width, i // cols * (height + 24)
        board.paste(img.resize((width, height)), (x, y + 24))
        draw.text((x + 6, y + 4), label, fill="white")
    board.save(path, quality=90)


def crop_mask(mask):
    ys, xs = np.where(mask)
    return Image.fromarray((mask[min(ys):max(ys)+1, min(xs):max(xs)+1] * 255).astype("uint8"))


def font_comparison(img, text, crop, mode, out):
    rgb = np.asarray(img.crop(crop)).astype(int)
    mask = (rgb.min(2) > 200) if mode == "white" else ((rgb[:, :, 2] > 150) & (rgb[:, :, 0] < 110) & (rgb[:, :, 1] < 110))
    target = crop_mask(mask)
    target.save(out / "title-mask.png")
    candidates = []
    faces = ["timesbd.ttf", "times.ttf", "timesi.ttf", "timesbi.ttf", "georgiab.ttf", "georgia.ttf", "georgiai.ttf", "cambriab.ttf", "arialbd.ttf", "calibrib.ttf"]
    pairs = [("Reference title (threshold mask)", target.convert("RGB"))]
    for name in faces:
        font_path = Path("C:/Windows/Fonts") / name
        if not font_path.exists():
            continue
        font = ImageFont.truetype(str(font_path), 160)
        canvas = Image.new("L", (4000, 300))
        ImageDraw.Draw(canvas).text((10, 10), text, font=font, fill=255)
        glyph = crop_mask(np.asarray(canvas) > 128)
        resized = glyph.resize(target.size, Image.Resampling.LANCZOS)
        a, b = np.asarray(target) > 128, np.asarray(resized) > 128
        iou = float((a & b).sum() / (a | b).sum())
        candidates.append({"file": name, "family": font.getname(), "normalizedMaskIoU": round(iou, 4), "nativeAspect": round(glyph.width/glyph.height, 4)})
        pairs.append((f"{name} IoU {iou:.3f}", resized.convert("RGB")))
    # Text samples use their natural aspect rather than the video sheet aspect.
    board = Image.new("RGB", (1100, len(pairs)*150), "#262626")
    draw = ImageDraw.Draw(board)
    for i, (label, sample) in enumerate(pairs):
        draw.text((10, i*150+3), label, fill="white")
        sample.thumbnail((1060, 115))
        board.paste(sample, (10, i*150+25))
    board.save(out / "font-comparison.jpg", quality=94)
    return {"text": text, "crop": crop, "method": "Binary glyph IoU after independent x/y normalization; indicative only, not font identification or pixel equivalence.", "referenceInkBox": list(target.size), "candidates": sorted(candidates, key=lambda c: -c["normalizedMaskIoU"])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fractions", type=Path, required=True)
    parser.add_argument("--matter", type=Path, required=True)
    args = parser.parse_args()
    for preset_id, source in [("fractions-dark", args.fractions), ("matter-light", args.matter)]:
        out = ROOT / "presets" / preset_id
        evidence = out / "evidence"
        evidence.mkdir(parents=True, exist_ok=True)
        probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(source)]))
        probe["format"]["filename"] = source.name
        with source.open("rb") as stream:
            source_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        dump(evidence / "source.json", {"sha256": source_hash, "probe": probe})
        duration = float(probe["format"]["duration"])
        all_images = [(f"{s:.2f}s", frame(source, s, 384)) for s in range(0, int(duration), 3)]
        for page, start in enumerate(range(0, len(all_images), 36), 1):
            sheet(all_images[start:start+36], evidence / f"overview-{page}.jpg")
        selected = [0, 4, 12, 28, 36, 68, 84, 100, 132, 164, 180, 200] if preset_id == "fractions-dark" else [0, 4, 12, 20, 28, 36, 44, 60, 76, 100, 102, 124, 160]
        selected_frames = {}
        for s in selected:
            img = frame(source, s)
            img.save(evidence / f"frame-{s:03}.png")
            selected_frames[s] = img
        for start, end in [(0, 4), (7, 11), (26, 30)]:
            sheet([(f"{s:.2f}s", frame(source, s, 384)) for s in np.arange(start, end, .25)], evidence / f"motion-{start:03}-{end:03}.jpg")
        bg = selected_frames[0].copy()
        if preset_id == "matter-light":
            # The opening contains a tiny incoming foreground tip. Translate one
            # graph-paper period from above ONLY in that documented 22x36 ROI.
            bg.paste(bg.crop((478, 540, 500, 576)), (478, 593))
        bg.save(out / "background.png")
        selected_frames[4].resize((640, 360)).save(out / "thumbnail.jpg", quality=94)
        palettes = {}
        for s, img in selected_frames.items():
            arr = np.asarray(img)
            colorful = arr[(arr.max(2).astype(int)-arr.min(2).astype(int) > 90) & (arr.max(2) > 160)]
            palettes[str(s)] = [{"rgb": list(rgb), "count": count} for rgb, count in Counter(map(tuple, (colorful//8*8).tolist())).most_common(8)]
        dump(evidence / "palette-samples.json", {"method": "RGB quantized down to steps of 8, chroma >90 and value >160. Observed decoded colors, not original authoring swatches.", "frames": palettes})
        match = font_comparison(selected_frames[4], "Comparer des fractions" if preset_id == "fractions-dark" else "Changement d'état", (100, 350, 1800, 700), "white" if preset_id == "fractions-dark" else "purple", evidence)
        dump(evidence / "font-analysis.json", match)
        if preset_id == "fractions-dark":
            numeral = evidence / "numeral"
            numeral.mkdir(exist_ok=True)
            dump(numeral / "analysis.json", font_comparison(selected_frames[12], "5", (500,350,750,700), "white", numeral))
        print(preset_id, json.dumps(match, ensure_ascii=False))


if __name__ == "__main__":
    main()
