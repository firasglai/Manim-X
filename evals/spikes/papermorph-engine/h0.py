"""H0 spike harness: measure the Papermorph engine against the eight gates of OPENSPEC_HTML.md section 2.2.

Throwaway evidence tooling, not product code. It runs in its own environment (Playwright + numpy), never in the
renderer's `.venv`, against a scratch book whose `lib/` is an unmodified copy of Papermorph's `engine/`:

    python h0.py --book <spike>/book --out evidence [--channel msedge]

Each scene is rendered by seeking: the page opens at `?beat=N&t=0`, the harness sets the beat clock and calls the
engine's evalTo() for every frame, screenshots the stage as PNG and pipes the frames into FFmpeg. Containment for every
browser: Chromium's OS sandbox on, a fresh temporary profile, an offline context, a DNS sinkhole and a dead proxy, and a
request filter that admits only file URLs under the approved roots (the book). Results are printed and written as JSON.
"""
import argparse, asyncio, base64, hashlib, io, json, os, platform, subprocess, sys, time
from pathlib import Path
from urllib.parse import unquote, urlparse
from PIL import Image
from playwright.async_api import async_playwright

STAGE_W, STAGE_H = 1600, 900
# A sandboxed (opaque-origin) file: document may load no local file at all, so the exercise preview is served from an
# app-owned origin, as a Tauri custom scheme would; `.invalid` never resolves, the request filter answers it.
APP_ORIGIN = 'https://evs-exercise.invalid/'
FLAT = '#frame { border-radius: 0 !important; box-shadow: none !important; } #bar, #cover { display: none !important; }'
LAUNCH_ARGS = ['--host-resolver-rules=MAP * ~NOTFOUND', '--proxy-server=http://127.0.0.1:9', '--proxy-bypass-list=<-loopback>',
               '--disable-background-networking', '--disable-component-update', '--disable-sync', '--no-first-run',
               '--disable-features=MediaRouter,OptimizationHints,Translate', '--disable-domain-reliability']


def file_path(url):
    p = urlparse(url)
    return Path(unquote(p.path.lstrip('/') if os.name == 'nt' else p.path)).resolve()


class Contained:
    """One browser + context under the spike's containment, logging every request decision."""

    def __init__(self, p, roots, channel=None):
        self.p, self.roots, self.channel, self.log = p, [r.resolve() for r in roots], channel, []

    async def __aenter__(self):
        kw = {'headless': True, 'chromium_sandbox': True, 'args': LAUNCH_ARGS}
        if self.channel:
            kw['channel'] = self.channel
        self.browser = await self.p.chromium.launch(**kw)
        return self

    async def context(self, scale=1.0, width=STAGE_W + 40, height=STAGE_H + 100):
        ctx = await self.browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=scale,
                                             offline=True, service_workers='block', accept_downloads=False)
        await ctx.route('**/*', self._route)
        return ctx

    async def _route(self, route):
        url = route.request.url
        if url.startswith(APP_ORIGIN):   # stands in for the app's custom scheme: served from the first root, never the network
            target = (self.roots[0] / unquote(urlparse(url).path).lstrip('/')).resolve()
            ok = target.is_file() and target.is_relative_to(self.roots[0])
            self.log.append({'url': url, 'allowed': ok})
            return await (route.fulfill(path=target) if ok else route.abort('blockedbyclient'))
        ok = url.startswith(('data:', 'blob:')) or (url.startswith('file:') and any(
            file_path(url).is_relative_to(r) for r in self.roots))
        self.log.append({'url': url if not url.startswith('data:') else 'data:…', 'allowed': ok})
        await (route.continue_() if ok else route.abort('blockedbyclient'))

    async def __aexit__(self, *exc):
        await self.browser.close()


async def chromium_processes(browser):
    """Command lines for this browser's process tree; failed queries are not evidence."""
    windows = os.name == 'nt'
    if not windows and sys.platform != 'darwin':
        raise RuntimeError('Browser process evidence is unsupported on this platform')
    cdp = await browser.new_browser_cdp_session()
    try:
        info = await cdp.send('SystemInfo.getProcessInfo')
    finally:
        await cdp.detach()
    roots = [p['id'] for p in info['processInfo'] if p['type'] == 'browser']
    if len(roots) != 1:
        raise RuntimeError('Cannot identify the launched browser process for sandbox evidence')
    if windows:
        ps = ("$ErrorActionPreference = 'Stop'; Get-CimInstance Win32_Process | "
              "Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress")
        result = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                                capture_output=True, text=True, check=True, timeout=30)
        records = json.loads(result.stdout)
        if isinstance(records, dict):
            records = [records]
    else:
        result = subprocess.run(['/bin/ps', '-axww', '-o', 'pid=', '-o', 'ppid=', '-o', 'command='],
                                capture_output=True, text=True, check=True, timeout=30)
        records = []
        for line in result.stdout.splitlines():
            if line.strip():
                pid, parent, *command = line.split(maxsplit=2)
                records.append({'ProcessId': int(pid), 'ParentProcessId': int(parent),
                                'CommandLine': command[0] if command else None})
    if not isinstance(records, list) or not any(p['ProcessId'] == roots[0] for p in records):
        raise RuntimeError('Launched browser is missing from the process query')
    owned = set(roots)
    while True:
        children = {p['ProcessId'] for p in records if p['ParentProcessId'] in owned}
        if children <= owned:
            break
        owned.update(children)
    commands = [p['CommandLine'] for p in records if p['ProcessId'] in owned]
    if not all(isinstance(c, str) and c.strip() for c in commands):
        raise RuntimeError('Browser process command lines are unavailable for sandbox evidence')
    return commands


async def open_beat(page, url, i):
    await page.goto(f'{url}?beat={i}&t=0')
    await page.wait_for_function('typeof BEATS !== "undefined" && P.i === %d && P.end > 0' % i, timeout=30000)
    await page.add_style_tag(content=FLAT)
    await page.evaluate('document.fonts.ready')
    await page.wait_for_timeout(300)


def pixel_hash(image):
    with Image.open(io.BytesIO(image)) as im:
        return hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()


async def render(box, book, chapter, fps, height, out_mp4, capture='cdp-png', jobs=1):
    """Seek-render one chapter to MP4 with `jobs` worker pages; returns per-frame hashes, beat facts and timings.

    Worker j shoots frames j, j + jobs, ...; like Papermorph's exporter it evaluates every frame time since its last
    shot, because a tween takes its start value when first reached.
    """
    scale = height / STAGE_H
    # Playwright screenshots honour the device scale factor; CDP captures take the output scale in their clip instead.
    ctx = await box.context(scale if capture == 'pw-png' else 1.0)
    errors = []
    url = (book / chapter / 'index.html').resolve().as_uri()
    t0 = time.perf_counter()
    pages = []
    for _ in range(jobs):
        pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)))
        pages.append({'page': pg, 'cdp': await ctx.new_cdp_session(pg), 'beat': None, 'last': -1})
    first = pages[0]['page']
    await open_beat(first, url, 0)
    if errors:
        raise RuntimeError(f'{chapter}: page errors at load: {errors[:3]}')
    beats = await first.evaluate('BEATS.map(b => ({id: b.id, ask: !!b.ask, silent: !!TIMINGS[b.id]?.silent, dur: TIMINGS[b.id]?.dur}))')
    clip = await first.locator('#stage').bounding_box()
    codec = 'mjpeg' if capture == 'cdp-jpeg' else 'png'
    part = out_mp4.with_suffix('.tmp.mp4')
    width = 2 * round((height * 16 / 9) / 2)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(fps), '-c:v', codec, '-i', '-',
                            '-vf', f'scale={width}:{height},setsar=1,format=yuv420p', '-c:v', 'libx264', '-crf', '18',
                            '-preset', 'medium', '-pix_fmt', 'yuv420p', str(part)], stdin=subprocess.PIPE)

    async def shoot(w, i, f):
        if w['beat'] != i:
            await open_beat(w['page'], url, i)
            w['beat'], w['last'] = i, -1
        await w['page'].evaluate('ts => { for (const t of ts) { P.t = t; evalTo(t); } }',
                                 [g / fps for g in range(w['last'] + 1, f + 1)])
        w['last'] = f
        if capture == 'pw-png':
            return await w['page'].screenshot(clip=clip, type='png')
        params = {'format': 'png' if capture == 'cdp-png' else 'jpeg', 'optimizeForSpeed': True, 'clip': {**clip, 'scale': scale}}
        if capture == 'cdp-jpeg':
            params['quality'] = 92
        return base64.b64decode((await w['cdp'].send('Page.captureScreenshot', params))['data'])

    byte_hashes, pixel_hashes, offset, facts = [], [], 0.0, []
    for i, b in enumerate(beats):
        if b['ask']:
            continue   # question beats are never part of a video
        await open_beat(first, url, i)
        pages[0]['beat'], pages[0]['last'] = i, -1
        end = await first.evaluate('P.end')
        count = round((offset + end) * fps) - round(offset * fps)
        for s in range(0, count, jobs):
            batch = list(range(s, min(count, s + jobs)))
            for img in await asyncio.gather(*(shoot(pages[k], i, f) for k, f in enumerate(batch))):
                byte_hashes.append(hashlib.sha256(img).hexdigest())
                pixel_hashes.append(pixel_hash(img))
                enc.stdin.write(img)
        facts.append({'beat': b['id'], 'silent': b['silent'], 'end_s': end, 'frames': count})
        offset += end
    enc.stdin.close(); enc.wait()
    elapsed = time.perf_counter() - t0
    await ctx.close()
    if errors or enc.returncode:
        part.unlink(missing_ok=True)
        raise RuntimeError(f'{chapter}: page errors {errors[:3]} encoder {enc.returncode}')
    part.replace(out_mp4)
    return {'chapter': chapter, 'fps': fps, 'height': height, 'beats': facts, 'frames': len(byte_hashes),
            'duration_s': round(offset, 3), 'render_s': round(elapsed, 2), 'frames_per_s': round(len(byte_hashes) / elapsed, 2),
            'byte_hashes': byte_hashes, 'pixel_hashes': pixel_hashes, 'mp4': out_mp4.name, 'mp4_bytes': out_mp4.stat().st_size}


def decoded_md5(mp4):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(mp4), '-f', 'framemd5', '-'], capture_output=True, text=True, check=True)
    return [line.rsplit(',', 1)[1].strip() for line in r.stdout.splitlines() if line and not line.startswith('#')]


def probe_stream(mp4):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                        'stream=width,height,r_frame_rate,nb_read_frames,pix_fmt', '-of', 'json', str(mp4)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)['streams'][0]


LAYOUT_JS = """t => {
  P.t = t; evalTo(t);
  const stage = document.querySelector('#stage svg') || document.querySelector('#stage');
  const sr = stage.getBoundingClientRect(), kx = 1600 / sr.width, ky = 900 / sr.height;
  const opacity = e => { let o = 1; for (let n = e; n && n !== stage; n = n.parentElement) { const v = n.getAttribute && n.getAttribute('opacity'); if (v !== null && v !== undefined) o *= +v; if (n.style && n.style.display === 'none') return 0; } return o; };
  const LEAF = 'text, path, circle, rect, use, line, polygon, polyline, ellipse, image';
  const shown = e => opacity(e) > 0.01 && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().width > 0;
  const union = rs => { const l = Math.min(...rs.map(r => r.left)), t = Math.min(...rs.map(r => r.top)), r = Math.max(...rs.map(r => r.right)), b = Math.max(...rs.map(r => r.bottom));
    return [(l - sr.left) * kx, (t - sr.top) * ky, (r - l) * kx, (b - t) * ky].map(v => Math.round(v * 10) / 10); };
  // the visible box: the union of the object's visible leaves (an undrawn stroke or a faded child adds nothing)
  const objects = [...document.querySelectorAll('[data-evs-id]')].filter(e => e.getAttribute('data-evs-id') !== 'scene-root')
    .map(e => { const leaves = (e.matches(LEAF) ? [e] : [...e.querySelectorAll(LEAF)]).filter(shown);
      return { id: e.getAttribute('data-evs-id'), visible: leaves.length > 0, bbox: leaves.length ? union(leaves.map(x => x.getBoundingClientRect())) : null,
               geometric_bbox: union([e.getBoundingClientRect()]), opacity: Math.round(opacity(e) * 1000) / 1000 }; });
  const drawables = [...document.querySelectorAll('#stage ' + LEAF.split(', ').join(', #stage '))]
    .filter(e => e.closest('[data-evs-id]') && shown(e));
  const unmapped = drawables.filter(e => { const o = e.closest('[data-evs-id]'); return o.getAttribute('data-evs-id') === 'scene-root'; });
  return { t, objects, visible_drawables: drawables.length, unmapped_drawables: unmapped.length,
           coverage: drawables.length ? Math.round((1 - unmapped.length / drawables.length) * 1000) / 1000 : 1 };
}"""


async def layout(box, book, chapter, times):
    ctx = await box.context(1.0)
    page = await ctx.new_page()
    url = (book / chapter / 'index.html').resolve().as_uri()
    out = []
    for i, ts in times.items():
        await open_beat(page, url, i)
        for t in ts:
            out.append({'beat': i, **await page.evaluate(LAYOUT_JS, t)})
    # control: an element drawn without a semantic id must lower coverage instead of vanishing from the report
    await page.evaluate("T(S.panel, 'untagged control', { x: 100, y: 820, size: 30 })")
    out.append({'beat': i, 'control': 'untagged-text-added', **await page.evaluate(LAYOUT_JS, ts[-1])})
    await ctx.close()
    return out


async def containment(box, book):
    ctx = await box.context(1.0)
    page = await ctx.new_page()
    await page.goto((book / 'ch09' / 'index.html').resolve().as_uri())
    await page.evaluate('window.__probeDone')
    result = await page.evaluate('window.__probe')
    await ctx.close()
    return result


async def exercise(box, book):
    """Gate 6: the exercise in a sandboxed iframe (allow-scripts only), graded offline, nothing persisted."""
    host = book / 'exercise-host.html'
    host.write_text('<!doctype html><meta charset="utf-8"><body style="margin:0">'
                    '<iframe id="x" sandbox="allow-scripts" src="ch03/index.html?beat=0" '
                    'style="width:1640px;height:1000px;border:0"></iframe>', encoding='utf-8')
    ctx = await box.context(1.0, 1700, 1100)
    page = await ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    await page.goto(APP_ORIGIN + 'exercise-host.html')
    frame = page.frame_locator('#x')
    await frame.locator('.card.quiz input.box').wait_for()
    inner = next(f for f in page.frames if f.url.endswith('ch03/index.html?beat=0'))
    await frame.locator('.card.quiz input.box').wait_for()
    steps = []

    async def feedback():
        fb = frame.locator('.card.quiz .fb')
        return {'class': await fb.get_attribute('class'), 'text': (await fb.inner_text()).strip()}

    box_input = frame.locator('.card.quiz input.box').first
    for answer in ['0.7', '3/4']:   # wrong, then an equivalent form of the authored 0.75
        await box_input.fill(answer)
        await frame.get_by_role('button', name='Check').click()
        steps.append({'question': 'p-decimal', 'answer': answer, **await feedback()})
    await frame.locator('.card.quiz .btn.go').click()
    for label in ['2/3', '2/4']:   # wrong choice, then the right one
        await frame.locator('.card.quiz button.opt', has_text=label).click()
        steps.append({'question': 'p-choice', 'answer': label, **await feedback()})
    score = await inner.evaluate('JSON.parse(JSON.stringify(SCORE))')
    storage = await inner.evaluate("(() => { try { localStorage.setItem('k', '1'); return 'WRITABLE'; } catch (e) { return 'blocked: ' + e.name; } })()")
    origin = await inner.evaluate('String(self.origin)')
    tauri = await inner.evaluate("['__TAURI__', '__TAURI_INTERNALS__', '__TAURI_IPC__'].filter(k => k in window)")
    parent_access = await inner.evaluate("(() => { try { return typeof parent.document; } catch (e) { return 'blocked: ' + e.name; } })()")
    await page.reload()
    await frame.locator('.card.quiz input.box').wait_for()
    inner = next(f for f in page.frames if f.url.endswith('ch03/index.html?beat=0'))
    after_reload = await inner.evaluate('JSON.parse(JSON.stringify(SCORE))')
    await ctx.close()
    return {'steps': steps, 'score_in_session': score, 'score_after_reload': after_reload, 'localStorage': storage,
            'frame_origin': origin, 'tauri_globals': tauri, 'parent_document': parent_access, 'page_errors': errors}


async def main(a):
    book, out = Path(a.book).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    media = Path(a.media).resolve(); media.mkdir(parents=True, exist_ok=True)
    report = {'machine': {'os': platform.platform(), 'cpu_threads': os.cpu_count(), 'python': sys.version.split()[0]},
              'channel': a.channel or 'playwright-chromium'}
    async with async_playwright() as p:
        async with Contained(p, [book], a.channel) as box:
            report['browser_version'] = box.browser.version
            procs = await chromium_processes(box.browser)
            report['sandbox'] = {'process_query': 'windows-cim' if os.name == 'nt' else 'macos-ps',
                                 'any_no_sandbox_flag': any('--no-sandbox' in c for c in procs), 'process_count': len(procs),
                                 'renderer_flags': sorted({f for c in procs if '--type=renderer' in c
                                                           for f in c.split() if f.startswith('--') and 'sandbox' in f})}
            report['containment'] = await containment(box, book)
            report['scenes'] = {}
            report['capture'], report['jobs'] = a.capture, a.jobs
            for ch in a.chapters:
                runs = []
                for k in range(a.repeats):
                    r = await render(box, book, ch, a.fps, a.height, media / f'{ch}-{a.height}p{a.fps}-{a.capture}-j{a.jobs}-run{k + 1}.mp4',
                                     a.capture, a.jobs)
                    r['stream'] = probe_stream(media / r['mp4'])
                    r['decoded_md5'] = decoded_md5(media / r['mp4'])
                    runs.append(r)
                first = runs[0]
                report['scenes'][ch] = {
                    'beats': first['beats'], 'frames': first['frames'], 'duration_s': first['duration_s'], 'stream': first['stream'],
                    'render_s': [r['render_s'] for r in runs], 'frames_per_s': [r['frames_per_s'] for r in runs],
                    'mp4_bytes': [r['mp4_bytes'] for r in runs],
                    'capture_bytes_identical': all(r['byte_hashes'] == first['byte_hashes'] for r in runs),
                    'capture_pixels_identical': all(r['pixel_hashes'] == first['pixel_hashes'] for r in runs),
                    'decoded_frames_identical': all(r['decoded_md5'] == first['decoded_md5'] for r in runs),
                    'mp4_files_identical': len({hashlib.sha256((media / r['mp4']).read_bytes()).hexdigest() for r in runs}) == 1,
                    'pixel_hashes': first['pixel_hashes'], 'decoded_md5': first['decoded_md5'],
                }
            if a.layout:
                report['layout'] = {'ch01': await layout(box, book, 'ch01', {1: [0.0, 1.0, 2.0, 3.2, 4.0, 5.6]}),
                                    'ch02': await layout(box, book, 'ch02', {0: [0.0, 1.2, 2.1, 2.9, 4.5]})}
            if a.exercise:
                report['exercise'] = await exercise(box, book)
            report['requests'] = {'allowed': sum(e['allowed'] for e in box.log),
                                  'blocked': sorted({e['url'] for e in box.log if not e['allowed']}),
                                  'audio_requests': sorted({e['url'] for e in box.log if e['url'].endswith(('.mp3', '.wav', '.ogg'))})}
    name = f"h0-{a.channel or 'chromium'}-{a.height}p{a.fps}-{a.capture}-j{a.jobs}.json"
    (out / name).write_text(json.dumps(report, indent=2), encoding='utf-8')
    slim = {k: v for k, v in report.items() if k not in ('layout', 'exercise', 'scenes')}
    slim['scenes'] = {ch: {k: v for k, v in s.items() if k not in ('pixel_hashes', 'decoded_md5', 'beats')}
                      for ch, s in report.get('scenes', {}).items()}
    print(json.dumps(slim, indent=2))
    print(f'written {out / name}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--book', required=True)
    ap.add_argument('--out', default='evidence')
    ap.add_argument('--media', default='media', help='MP4 output folder (not committed)')
    ap.add_argument('--chapters', nargs='*', default=['ch01', 'ch02'], help='scenes to render (none: probes only)')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--height', type=int, default=1080)
    ap.add_argument('--repeats', type=int, default=2)
    ap.add_argument('--channel', help='e.g. msedge for the installed Edge (gate 7)')
    ap.add_argument('--capture', choices=['cdp-png', 'cdp-jpeg', 'pw-png'], default='cdp-png')
    ap.add_argument('--jobs', type=int, default=1, help='worker pages shooting frames at once')
    ap.add_argument('--layout', action='store_true')
    ap.add_argument('--exercise', action='store_true')
    asyncio.run(main(ap.parse_args()))
