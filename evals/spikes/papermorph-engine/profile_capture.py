"""H0 gate 8 follow-up: where a seek-rendered frame's time goes, and which capture settings change it.

    python profile_capture.py --book <spike>/book [--frames 30]

For one chapter at 1080p it times, per frame, the seek (P.t + evalTo) and the stage capture under several settings:
CDP Page.captureScreenshot as PNG and JPEG, each with and without optimizeForSpeed, with and without --enable-gpu.
Same containment as h0.py.
"""
import argparse, asyncio, base64, json, time
from pathlib import Path
from playwright.async_api import async_playwright
import h0


async def run(p, book, chapter, frames, gpu, height=1080):
    h0.LAUNCH_ARGS_SAVED = getattr(h0, 'LAUNCH_ARGS_SAVED', list(h0.LAUNCH_ARGS))
    h0.LAUNCH_ARGS[:] = h0.LAUNCH_ARGS_SAVED + (['--enable-gpu'] if gpu else [])
    out = {}
    async with h0.Contained(p, [book]) as box:
        ctx = await box.context(1.0)   # every capture takes the output scale in its CDP clip
        page = await ctx.new_page()
        url = (book / chapter / 'index.html').resolve().as_uri()
        await h0.open_beat(page, url, 0)
        clip = await page.locator('#stage').bounding_box()
        cdp = await ctx.new_cdp_session(page)

        async def seek(f):
            await page.evaluate('t => { P.t = t; evalTo(t); }', f / 30)

        captures = {
            'cdp_png_default': lambda: cdp.send('Page.captureScreenshot', {'format': 'png', 'clip': {**clip, 'scale': height / h0.STAGE_H}}),
            'cdp_jpeg_default': lambda: cdp.send('Page.captureScreenshot', {'format': 'jpeg', 'quality': 92, 'clip': {**clip, 'scale': height / h0.STAGE_H}}),
            'cdp_png_fast': lambda: cdp.send('Page.captureScreenshot', {'format': 'png', 'optimizeForSpeed': True, 'clip': {**clip, 'scale': height / h0.STAGE_H}}),
            'cdp_jpeg_fast': lambda: cdp.send('Page.captureScreenshot', {'format': 'jpeg', 'quality': 92, 'optimizeForSpeed': True, 'clip': {**clip, 'scale': height / h0.STAGE_H}}),
        }
        for name, cap in captures.items():
            seek_s = cap_s = 0.0
            for f in range(frames):
                t0 = time.perf_counter(); await seek(f); t1 = time.perf_counter()
                r = await cap(); t2 = time.perf_counter()
                seek_s += t1 - t0; cap_s += t2 - t1
            size = len(r) if isinstance(r, bytes) else len(base64.b64decode(r['data']))
            out[name] = {'seek_ms': round(1000 * seek_s / frames, 1), 'capture_ms': round(1000 * cap_s / frames, 1),
                         'fps': round(frames / (seek_s + cap_s), 2), 'last_frame_bytes': size}
        await ctx.close()
    return out


async def main(a):
    book = Path(a.book).resolve()
    async with async_playwright() as p:
        report = {'chapter': a.chapter, 'frames': a.frames, 'software': await run(p, book, a.chapter, a.frames, False),
                  'enable_gpu': await run(p, book, a.chapter, a.frames, True)}
    print(json.dumps(report, indent=2))
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--book', required=True)
    ap.add_argument('--chapter', default='ch01')
    ap.add_argument('--frames', type=int, default=30)
    ap.add_argument('--out')
    asyncio.run(main(ap.parse_args()))
