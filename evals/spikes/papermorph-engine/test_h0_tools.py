"""Focused H0 tooling regressions; no browser, runtime copy or FFmpeg required."""
import asyncio
import base64
import io
import json
import os
import subprocess
import weakref
from contextlib import aclosing
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import numpy as np
import pytest
from PIL import Image

import h0
import pixel_diff


@pytest.fixture
def process_query(monkeypatch):
    monkeypatch.setattr(h0, 'os', SimpleNamespace(name='nt'))
    cdp = SimpleNamespace(
        send=AsyncMock(return_value={'processInfo': [{'type': 'browser', 'id': 100}]}),
        detach=AsyncMock(),
    )
    browser = SimpleNamespace(new_browser_cdp_session=AsyncMock(return_value=cdp))
    run = Mock()
    monkeypatch.setattr(h0.subprocess, 'run', run)
    return browser, cdp, run


def test_process_evidence_uses_only_launched_browser_tree(process_query):
    browser, cdp, run = process_query
    records = [
        {'ProcessId': 201, 'ParentProcessId': 200, 'CommandLine': 'chrome --type=renderer --no-sandbox'},
        {'ProcessId': 102, 'ParentProcessId': 101, 'CommandLine': 'chrome --type=renderer'},
        {'ProcessId': 100, 'ParentProcessId': 99, 'CommandLine': 'chrome --user-data-dir=spike'},
        {'ProcessId': 200, 'ParentProcessId': 99, 'CommandLine': 'chrome --no-sandbox'},
        {'ProcessId': 101, 'ParentProcessId': 100, 'CommandLine': 'chrome --type=gpu-process'},
    ]
    run.return_value = SimpleNamespace(stdout=json.dumps(records))
    commands = asyncio.run(h0.chromium_processes(browser))
    assert set(commands) == {records[i]['CommandLine'] for i in [1, 2, 4]}
    assert not any('--no-sandbox' in c for c in commands)
    cdp.send.assert_awaited_once_with('SystemInfo.getProcessInfo')
    cdp.detach.assert_awaited_once()
    assert run.call_args.kwargs['check'] is True
    assert run.call_args.kwargs['timeout'] == 30
    assert "$ErrorActionPreference = 'Stop'" in run.call_args.args[0][-1]


def test_owned_no_sandbox_flag_is_not_hidden(process_query):
    browser, _, run = process_query
    run.return_value = SimpleNamespace(stdout=json.dumps(
        {'ProcessId': 100, 'ParentProcessId': 99, 'CommandLine': 'chrome --no-sandbox'}))
    assert asyncio.run(h0.chromium_processes(browser)) == ['chrome --no-sandbox']


@pytest.mark.parametrize('error', [
    subprocess.CalledProcessError(1, 'powershell'),
    subprocess.TimeoutExpired('powershell', 30),
])
def test_process_query_failure_cannot_be_clean_evidence(process_query, error):
    browser, _, run = process_query
    run.side_effect = error
    with pytest.raises(type(error)):
        asyncio.run(h0.chromium_processes(browser))


@pytest.mark.parametrize('stdout', [
    '', 'not json', 'null', '[]',
    '[{"ProcessId": 200, "ParentProcessId": 99, "CommandLine": "chrome"}]',
    '[{"ProcessId": 100, "ParentProcessId": 99, "CommandLine": null}]',
])
def test_missing_or_unreadable_process_evidence_is_rejected(process_query, stdout):
    browser, _, run = process_query
    run.return_value = SimpleNamespace(stdout=stdout)
    with pytest.raises((ValueError, RuntimeError)):
        asyncio.run(h0.chromium_processes(browser))


def test_cdp_failure_detaches_session(process_query):
    browser, cdp, run = process_query
    cdp.send.side_effect = RuntimeError('CDP failed')
    with pytest.raises(RuntimeError, match='CDP failed'):
        asyncio.run(h0.chromium_processes(browser))
    cdp.detach.assert_awaited_once()
    run.assert_not_called()


def test_missing_browser_pid_is_rejected(process_query):
    browser, cdp, run = process_query
    cdp.send.return_value = {'processInfo': [{'type': 'renderer', 'id': 101}]}
    with pytest.raises(RuntimeError, match='identify'):
        asyncio.run(h0.chromium_processes(browser))
    cdp.detach.assert_awaited_once()
    run.assert_not_called()


def test_macos_process_evidence_uses_only_launched_browser_tree(process_query, monkeypatch):
    browser, cdp, run = process_query
    monkeypatch.setattr(h0, 'os', SimpleNamespace(name='posix'))
    monkeypatch.setattr(h0, 'sys', SimpleNamespace(platform='darwin'))
    run.return_value = SimpleNamespace(stdout=(
        ' 200  99 unrelated --no-sandbox\n'
        ' 102 101 Chromium Helper --type=renderer\n'
        ' 100  99 /path with spaces/Chromium --headless\n'
        ' 101 100 Chromium Helper --type=gpu-process\n'
    ))
    assert asyncio.run(h0.chromium_processes(browser)) == [
        'Chromium Helper --type=renderer',
        '/path with spaces/Chromium --headless',
        'Chromium Helper --type=gpu-process',
    ]
    assert run.call_args.args[0] == ['/bin/ps', '-axww', '-o', 'pid=', '-o', 'ppid=', '-o', 'command=']
    assert run.call_args.kwargs['check'] is True
    cdp.detach.assert_awaited_once()


@pytest.mark.parametrize('stdout', ['', '200 99 unrelated\n', '100 99\n'])
def test_macos_missing_process_evidence_is_rejected(process_query, monkeypatch, stdout):
    browser, _, run = process_query
    monkeypatch.setattr(h0, 'os', SimpleNamespace(name='posix'))
    monkeypatch.setattr(h0, 'sys', SimpleNamespace(platform='darwin'))
    run.return_value = SimpleNamespace(stdout=stdout)
    with pytest.raises(RuntimeError):
        asyncio.run(h0.chromium_processes(browser))


def test_unsupported_platform_does_not_report_clean_evidence(process_query, monkeypatch):
    browser, _, run = process_query
    monkeypatch.setattr(h0, 'os', SimpleNamespace(name='posix'))
    monkeypatch.setattr(h0, 'sys', SimpleNamespace(platform='linux'))
    with pytest.raises(RuntimeError, match='unsupported'):
        asyncio.run(h0.chromium_processes(browser))
    run.assert_not_called()


@pytest.fixture
def frame_box(monkeypatch):
    image = io.BytesIO()
    Image.new('RGB', (4, 3), 'black').save(image, format='PNG')
    cdp = SimpleNamespace(send=AsyncMock(return_value={
        'data': base64.b64encode(image.getvalue()).decode('ascii'),
    }))
    page = SimpleNamespace(
        evaluate=AsyncMock(side_effect=lambda code, *args: 2 if code == 'BEATS.length' else 0.1),
        locator=Mock(return_value=SimpleNamespace(bounding_box=AsyncMock(
            return_value={'x': 0, 'y': 0, 'width': 4, 'height': 3}))),
    )
    ctx = SimpleNamespace(
        new_page=AsyncMock(return_value=page),
        new_cdp_session=AsyncMock(return_value=cdp),
        close=AsyncMock(),
    )
    box = SimpleNamespace(context=AsyncMock(return_value=ctx))
    monkeypatch.setattr(h0, 'open_beat', AsyncMock())
    return box, ctx, cdp


@pytest.mark.parametrize(('limit', 'expected'), [(None, 6), (0, 0), (1, 2), (2, 4), (10, 6)])
def test_frame_cap_including_zero(frame_box, tmp_path, limit, expected):
    box, ctx, cdp = frame_box

    async def collect():
        return [key async for key, _ in pixel_diff.frames(box, tmp_path, 'ch01', max_frames=limit)]

    keys = asyncio.run(collect())
    assert len(keys) == expected
    assert cdp.send.await_count == expected
    ctx.close.assert_awaited_once()


def test_selected_beat_is_the_only_one_captured(frame_box, tmp_path):
    box, ctx, _ = frame_box

    async def collect():
        return [key async for key, _ in pixel_diff.frames(box, tmp_path, 'ch01', only_beat=1)]

    assert asyncio.run(collect()) == [(1, 0), (1, 1), (1, 2)]
    ctx.close.assert_awaited_once()


@pytest.mark.parametrize('beat', [-1, 2, 100])
def test_out_of_range_beat_fails_without_capture(frame_box, tmp_path, beat):
    box, ctx, cdp = frame_box
    with pytest.raises(ValueError, match='beat index'):
        asyncio.run(anext(pixel_diff.frames(box, tmp_path, 'ch01', only_beat=beat)))
    cdp.send.assert_not_awaited()
    ctx.close.assert_awaited_once()


def test_negative_frame_cap_fails_before_context_creation(frame_box, tmp_path):
    box, _, _ = frame_box
    with pytest.raises(ValueError, match='non-negative'):
        asyncio.run(anext(pixel_diff.frames(box, tmp_path, 'ch01', max_frames=-1)))
    box.context.assert_not_awaited()


def test_capture_failure_closes_context(frame_box, tmp_path):
    box, ctx, cdp = frame_box
    cdp.send.side_effect = RuntimeError('capture failed')
    with pytest.raises(RuntimeError, match='capture failed'):
        asyncio.run(anext(pixel_diff.frames(box, tmp_path, 'ch01')))
    ctx.close.assert_awaited_once()


async def sequence(items):
    for item in items:
        yield item


def test_pixel_comparison_retains_numeric_diff_evidence():
    x = np.zeros((3, 4, 3), dtype=np.int16)
    y = x.copy()
    y[1, 1, 0], y[2, 3, 2] = 255, 3
    count, diffs = asyncio.run(pixel_diff.compare_frames(
        sequence([((0, 0), x), ((0, 1), x)]),
        sequence([((0, 0), x), ((0, 1), y)])))
    assert count == 2
    assert diffs == [{'beat': 0, 'frame': 1, 'pixels': 2, 'max_abs': 255, 'bbox_xywh': [1, 1, 3, 2]}]


def test_comparison_streams_paired_frames_with_bounded_live_arrays():
    refs, produced = [], [0, 0]

    async def stream(side):
        for i in range(200):
            produced[side] += 1
            assert abs(produced[0] - produced[1]) <= 1
            image = np.zeros((3, 4, 3), dtype=np.int16)
            refs.append(weakref.ref(image))
            assert sum(ref() is not None for ref in refs) <= 4
            yield (0, i), image

    assert asyncio.run(pixel_diff.compare_frames(stream(0), stream(1))) == (200, [])
    assert all(ref() is None for ref in refs)


@pytest.mark.parametrize('right', [
    [],
    [((0, 1), np.zeros((3, 4, 3), dtype=np.int16))],
    [((0, 0), np.zeros((1, 1, 3), dtype=np.int16))],
])
def test_comparison_rejects_mismatched_sequences(right):
    left = [((0, 0), np.zeros((3, 4, 3), dtype=np.int16))]
    with pytest.raises(ValueError, match='do not match'):
        asyncio.run(pixel_diff.compare_frames(sequence(left), sequence(right)))


def test_invalid_beat_does_not_replace_report(frame_box, tmp_path, monkeypatch):
    box, ctx, _ = frame_box
    playwright = AsyncMock()
    contained = AsyncMock()
    contained.__aenter__.return_value = box
    monkeypatch.setattr(pixel_diff, 'async_playwright', Mock(return_value=playwright))
    monkeypatch.setattr(h0, 'Contained', Mock(return_value=contained))
    report = tmp_path / 'report.json'
    report.write_text('previous evidence', encoding='utf-8')
    args = SimpleNamespace(book=tmp_path, chapter='ch01', beat=2, max_frames=0, extra_arg=[], out=report)
    with pytest.raises(ValueError, match='beat index'):
        asyncio.run(pixel_diff.main(args))
    assert report.read_text(encoding='utf-8') == 'previous evidence'
    ctx.close.assert_awaited_once()


@pytest.mark.skipif(os.name != 'nt' or os.environ.get('EVS_H0_LIVE_TESTS') != '1',
                    reason='opt-in Windows browser smoke; requires a locally installed browser')
def test_live_process_scope_and_streamed_capture(tmp_path):
    chapter = tmp_path / 'ch01'
    chapter.mkdir()
    (chapter / 'index.html').write_text("""
        <!doctype html><div id="stage" style="width:1600px;height:900px"></div>
        <script>
        const BEATS = ['one', 'two'];
        const P = {i: +(new URLSearchParams(location.search).get('beat') || 0), end: 0.1, t: 0};
        function evalTo(t) { document.querySelector('#stage').style.background = t ? 'blue' : 'red'; }
        </script>
    """, encoding='utf-8')
    channel = os.environ.get('EVS_H0_BROWSER_CHANNEL') or None

    async def smoke():
        async with pixel_diff.async_playwright() as p:
            unrelated = await p.chromium.launch(channel=channel, headless=True, chromium_sandbox=False)
            try:
                assert any('--no-sandbox' in c for c in await h0.chromium_processes(unrelated))
                async with h0.Contained(p, [tmp_path], channel) as box:
                    commands = await h0.chromium_processes(box.browser)
                    assert commands and not any('--no-sandbox' in c for c in commands)
                    async with aclosing(pixel_diff.frames(box, tmp_path, 'ch01', max_frames=1)) as first, \
                            aclosing(pixel_diff.frames(box, tmp_path, 'ch01', max_frames=1)) as second:
                        assert await pixel_diff.compare_frames(first, second) == (2, [])
                    assert [item async for item in pixel_diff.frames(
                        box, tmp_path, 'ch01', max_frames=0)] == []
                    with pytest.raises(ValueError, match='beat index'):
                        await anext(pixel_diff.frames(box, tmp_path, 'ch01', only_beat=2))
                    assert box.browser.contexts == []
            finally:
                await unrelated.close()

    asyncio.run(smoke())
