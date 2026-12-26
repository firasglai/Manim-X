"""Regenerate reviewed data-only cross-process fixtures; run from the repository root."""
from copy import deepcopy
import json
from pathlib import Path

from renderer_agent.planning.style_bindings import build_binding, canonical, digest, resolve_tokens, _read_json, _source_number_canonical

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]


def write(name, value):
    (ROOT / name).write_bytes(canonical(value) + b'\n')


def main():
    legacy = json.loads((REPO / 'examples/typed-planning/valid-chain/06-style-charter.json').read_text())
    legacy['upstreamArtifacts'] = []
    legacy['content']['layout'] = {'safeMarginPercent': 15, 'rules': ['Keep content inside the safe frame.']}
    legacy['contentHash'] = digest(canonical(legacy['content']))
    write('legacy.json', legacy)
    native = deepcopy(legacy)
    native['artifactId'] = 'style_native'
    native['content'] = {key: legacy['content'][key] for key in ('camera', 'pacing', 'captions', 'accessibility')}
    native['content']['tokenVersion'] = 1
    native['content']['camera'] = ['Preserve the frame: caf\u00e9, \u0394, \u6559\u5b66, \U0001f30d.']
    tokens = resolve_tokens(legacy['content'])
    tokens['layouts']['diagram'] = {'xMin': 0.2, 'xMax': 0.8, 'yMin': 0.15, 'yMax': 0.65}
    tokens['safeMargins'] = {'left': 0.1, 'right': 0.12, 'bottom': 0.08, 'top': 0.09}
    font = b'EVS font integrity test bytes; not a renderable font.\n'
    font_path = ROOT / 'assets/fonts/fixture.ttf'
    font_path.parent.mkdir(parents=True, exist_ok=True)
    font_path.write_bytes(font)
    tokens['assets'] = [{'id': 'bodyFont', 'kind': 'font', 'path': 'assets/fonts/fixture.ttf', 'contentHash': digest(font)}]
    tokens['typography']['body']['fontAsset'] = 'bodyFont'
    native['content']['tokens'] = tokens
    native['contentHash'] = digest(canonical(native['content']))
    write('native.json', native)
    roundtrip = {'unicode': 'caf\u00e9 \u0394 \u6559\u5b66 \U0001f30d', 'numbers': [0.1, 0.15, 0.65, 1.0, -0.0, 1e-7, 1e-5, 1e16]}
    write('python-canonical-roundtrip.json', {'value': roundtrip, 'canonicalUtf8': canonical(roundtrip).decode('utf-8'), 'contentHash': digest(canonical(roundtrip))})
    source_style = deepcopy(native)
    background = b'EVS background integrity fixture; not a renderable PNG.\n'
    background_path = 'assets/images/presets/fractions-dark/' + '1' * 64 + '/background.png'
    destination = ROOT / background_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(background)
    source_style['content']['visualPreset'] = {'id': 'fractions-dark', 'name': 'Source numbers', 'version': '1',
        'manifestHash': '1' * 64, 'backgroundPath': background_path, 'backgroundHash': digest(background),
        'renderRecipe': {'numericCases': 'NUMERIC_CASES'}, 'generationRules': 'Preserve caf\u00e9 \U0001f30d'}
    raw = canonical(source_style).decode().replace('"NUMERIC_CASES"', '[1e-7,1e-5,1e16,0.1,0.15,0.65,1.0,-0.0]')
    path = ROOT / 'source-numbers.json'
    path.write_text(raw, encoding='utf-8')
    parsed = _read_json(path)
    source_hash = digest(_source_number_canonical(parsed['content']))
    raw = raw.replace(source_style['contentHash'], source_hash)
    path.write_text(raw + '\n', encoding='utf-8')
    write('source-numbers.expected.json', {'verifierVersion': 'style-source-numbers-1',
        'styleRef': {'artifactId': source_style['artifactId'], 'revision': source_style['revision'], 'contentHash': source_hash},
        'parsedCanonicalHash': digest(canonical(parsed['content'])), 'sourceCanonicalHash': source_hash})
    cases = {}
    for name, change in {
        'unknown-version': lambda c: c.update(tokenVersion=2),
        'unpaired-version': lambda c: c.pop('tokens'),
        'bad-color': lambda c: c['tokens']['colors'].update(text='red; } body { display:none'),
        'bad-font': lambda c: c['tokens']['typography']['body'].update(fontFamily='Inter"; url(https://bad)'),
        'bounds': lambda c: c['tokens']['layouts']['diagram'].update(yMax=1.2),
        'asset-traversal': lambda c: c['tokens']['assets'][0].update(path='assets/fonts/../../secret.ttf'),
        'font-kind': lambda c: c['tokens']['assets'][0].update(path='assets/images/font.ttf'),
        'unresolved-color': lambda c: c['tokens']['typography']['body'].update(colorToken='missing'),
        'inverted-bounds': lambda c: c['tokens']['layouts']['diagram'].update(yMin=0.9),
    }.items():
        value = deepcopy(native)
        change(value['content'])
        value['contentHash'] = digest(canonical(value['content']))
        write(f'invalid-{name}.json', value)
        cases[name] = {'schemaValid': name in {'unresolved-color', 'inverted-bounds'}}
    write('invalid-cases.json', cases)
    for name, style in [('legacy', legacy), ('native', native)]:
        for engine, suffix in [('manim', 'py'), ('html', 'css')]:
            binding = build_binding(style, engine, ROOT)
            write(f'{name}-{engine}.manifest.json', binding.manifest)
            (ROOT / f'{name}-{engine}.{suffix}').write_bytes(binding.data)
            write(f'{name}-{engine}.identity.json', {'identity': binding.identity})
            if name == 'native':
                write(f'verify-{engine}.request.json', {'projectPath': 'C:/EVS/fixture-project', 'sceneId': 'scene_fixture', 'styleRef': binding.manifest['styleRef'], 'engineKind': engine})
                write(f'verify-{engine}.result.json', {'manifest': binding.manifest, 'bindingUtf8': binding.data.decode('utf-8'), 'identity': binding.identity})


if __name__ == '__main__':
    main()
