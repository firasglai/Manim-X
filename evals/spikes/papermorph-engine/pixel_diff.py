"""H0 gate 4 follow-up: which captured frames differ between two identical renders, where, and by how much.

    python pixel_diff.py --book <spike>/book --chapter ch01 [--out evidence/pixel-diff-ch01.json]

Renders the chapter's frames twice in fresh contexts of one contained browser (CDP PNG, 1080p30, one worker) and
compares the decoded RGB arrays frame by frame.
"""
import argparse, asyncio, base64, io, json
from pathlib import Path
import numpy as np
from PIL import Image
from playwright.async_api import async_playwright
import h0


async def frames(box, book, chapter, fps=30, height=1080, only_beat=None, max_frames=None):
    ctx = await box.context(1.0)
    page = await ctx.new_page()
    cdp = await ctx.new_cdp_session(page)
    url = (book / chapter / 'index.html').resolve().as_uri()
    await h0.open_beat(page, url, 0)
    beats = await page.evaluate('BEATS.length')
    clip = await page.locator('#stage').bounding_box()
    out = []
    for i in range(beats):
        if only_beat is not None and i != only_beat:
            continue
        await h0.open_beat(page, url, i)
        end = await page.evaluate('P.end')
        for f in range(min(round(end * fps), max_frames or 10 ** 9)):
            await page.evaluate('t => { P.t = t; evalTo(t); }', f / fps)
            r = await cdp.send('Page.captureScreenshot', {'format': 'png', 'optimizeForSpeed': True,
                                                         'clip': {**clip, 'scale': height / h0.STAGE_H}})
            out.append(((i, f), np.asarray(Image.open(io.BytesIO(base64.b64decode(r['data']))).convert('RGB'), dtype=np.int16)))
    await ctx.close()
    return out


async def main(a):
    book = Path(a.book).resolve()
    h0.LAUNCH_ARGS.extend(a.extra_arg)
    async with async_playwright() as p:
        async with h0.Contained(p, [book]) as box:
            first = await frames(box, book, a.chapter, only_beat=a.beat, max_frames=a.max_frames)
            second = await frames(box, book, a.chapter, only_beat=a.beat, max_frames=a.max_frames)
    diffs = []
    for ((key, x), (_, y)) in zip(first, second):
        d = np.abs(x - y)
        if d.any():
            ys, xs = np.nonzero(d.max(axis=2))
            diffs.append({'beat': key[0], 'frame': key[1], 'pixels': int(len(ys)), 'max_abs': int(d.max()),
                          'bbox_xywh': [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]})
    report = {'chapter': a.chapter, 'extra_args': a.extra_arg, 'beat': a.beat, 'frames': len(first),
              'differing_frames': len(diffs), 'diffs': diffs}
    print(json.dumps({**report, 'diffs': diffs[:12]}, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--book', required=True)
    ap.add_argument('--chapter', default='ch01')
    ap.add_argument('--beat', type=int, help='only this beat index')
    ap.add_argument('--max-frames', type=int, help='at most this many frames per beat')
    ap.add_argument('--extra-arg', action='append', default=[], help='an extra Chromium switch (repeatable)')
    ap.add_argument('--out')
    asyncio.run(main(ap.parse_args()))
