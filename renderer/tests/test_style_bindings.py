from __future__ import annotations

import ast
from copy import deepcopy
import json
import io
import os
from pathlib import Path
import subprocess
import sys

import pytest

from renderer_agent.planning import style_bindings as sb
from renderer_agent.planning.validation import validate

FIXTURES = Path(__file__).resolve().parents[2] / 'schemas/fixtures/style-bindings'


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding='utf-8'))


def rehash(style):
    style['contentHash'] = sb.digest(sb.canonical(style['content']))
    return style


@pytest.mark.parametrize('name', ['legacy', 'native'])
@pytest.mark.parametrize('engine,suffix', [('manim', 'py'), ('html', 'css')])
def test_cross_process_contract_and_deterministic_rebuild(name, engine, suffix, tmp_path):
    style = load(f'{name}.json')
    before = deepcopy(style)
    assert validate('style-charter.schema.json', style)['valid']
    binding = sb.build_binding(style, engine, FIXTURES)
    assert binding.manifest == load(f'{name}-{engine}.manifest.json')
    assert validate('style-binding-manifest.schema.json', binding.manifest)['valid']
    assert binding.data == (FIXTURES / f'{name}-{engine}.{suffix}').read_bytes()
    assert binding.identity == load(f'{name}-{engine}.identity.json')['identity']
    assert sb.build_binding(style, engine, FIXTURES) == binding
    assert style == before
    sb.stage_binding(binding, tmp_path)
    assert (tmp_path / f'evs_style.{suffix}').read_bytes() == binding.data
    for relative, data in binding.assets.items():
        assert (tmp_path / relative).read_bytes() == data


@pytest.mark.parametrize('name', load('invalid-cases.json') if (FIXTURES / 'invalid-cases.json').exists() else [])
def test_invalid_cross_process_fixtures(name):
    style = load(f'invalid-{name}.json')
    assert validate('style-charter.schema.json', style)['valid'] == load('invalid-cases.json')[name]['schemaValid']
    with pytest.raises(ValueError):
        sb.build_binding(style, 'html', FIXTURES)


def test_generated_module_is_literal_data_only():
    tree = ast.parse(sb.build_binding(load('native.json'), 'manim', FIXTURES).data)
    assert {node.targets[0].id for node in tree.body} == sb.BINDING_NAMES
    for node in tree.body:
        assert isinstance(node, ast.Assign)
        ast.literal_eval(node.value)  # Never execute/import the generated module.


def test_complete_css_roles_and_y_up_conversion():
    css = sb.build_binding(load('native.json'), 'html', FIXTURES).data.decode()
    assert '--evs-layout-diagram-top: 35.00000000%;' in css
    assert '--evs-layout-diagram-height: 50.00000000%;' in css
    assert '--evs-margin-top: 9.00000000%;' in css
    assert '--board: #0C0C0B;' in css
    assert '--chalk: #FAF9F5;' in css
    assert '--bg:' not in css and '--fg:' not in css
    for role in sb.ROLES:
        for field in ('font', 'size', 'weight', 'text-color', 'line-spacing', 'max-width'):
            assert f'--evs-{field}-{role}:' in css
    assert '@font-face' in css and 'assets/fonts/fixture.ttf' in css


@pytest.mark.parametrize('mutation,match', [
    (lambda c: c['typography']['roles'].pop(), 'Unresolved typography role'),
    (lambda c: c.update(layout=['no numeric margin']), 'Unresolved legacy style role'),
    (lambda c: c['typography']['roles'][0].update(colorToken='missing'), 'Unresolved typography color'),
    (lambda c: c['typography']['roles'].append(c['typography']['roles'][0]), 'Duplicate legacy typography'),
    (lambda c: c['palette']['tokens'].append(c['palette']['tokens'][0]), 'Duplicate legacy color'),
])
def test_legacy_mapping_errors_are_explicit(mutation, match):
    content = load('legacy.json')['content']
    mutation(content)
    with pytest.raises(ValueError, match=match):
        sb.resolve_tokens(content)


def test_historical_minimal_typography_maps_without_mutation():
    content = load('legacy.json')['content']
    del content['typography']['roles']
    before = deepcopy(content)
    tokens = sb.resolve_tokens(content)
    assert set(tokens['typography']) == set(sb.ROLES)
    assert tokens['typography']['mathPrimary']['fontSize'] == content['typography']['mathSize']
    assert content == before


@pytest.mark.parametrize('version', [0, 2, True, '1', None])
def test_unknown_token_versions(version):
    content = load('native.json')['content']
    content['tokenVersion'] = version
    with pytest.raises(ValueError, match='version'):
        sb.resolve_tokens(content)


@pytest.mark.parametrize('field,value', [('revision', 0), ('artifactId', '../style'), ('contentHash', '0' * 64), ('status', 'draft'), ('schemaVersion', 99)])
def test_mismatched_or_invalid_artifacts(field, value):
    style = load('native.json')
    style[field] = value
    with pytest.raises(ValueError):
        sb.build_binding(style, 'manim', FIXTURES)


def test_missing_and_changed_assets(tmp_path):
    style = load('native.json')
    with pytest.raises(ValueError, match='Missing style asset'):
        sb.build_binding(style, 'html', tmp_path)
    target = tmp_path / style['content']['tokens']['assets'][0]['path']
    target.parent.mkdir(parents=True)
    target.write_bytes(b'corrupted')
    with pytest.raises(ValueError, match='integrity failure'):
        sb.build_binding(style, 'html', tmp_path)


def test_symlink_asset_escape(tmp_path):
    outside = tmp_path / 'outside.ttf'
    outside.write_bytes(b'outside')
    root = tmp_path / 'project'
    path = root / 'assets/fonts/fixture.ttf'
    path.parent.mkdir(parents=True)
    try:
        path.symlink_to(outside)
    except OSError:
        pytest.skip('Host does not permit symlink creation')
    with pytest.raises(ValueError, match='escapes project'):
        sb.build_binding(load('native.json'), 'manim', root)


@pytest.mark.parametrize('damage', ['bytes', 'asset', 'missing', 'manifest', 'path'])
def test_staging_revalidates_all_bytes_before_writing(damage, tmp_path):
    binding = sb.build_binding(load('native.json'), 'manim', FIXTURES)
    manifest, assets, data = deepcopy(binding.manifest), dict(binding.assets), binding.data
    if damage == 'bytes':
        data += b'bad'
    elif damage == 'asset':
        assets[next(iter(assets))] = b'bad'
    elif damage == 'missing':
        assets.clear()
    elif damage == 'manifest':
        manifest['formatVersion'] = 99
    else:
        manifest['assets'][0]['path'] = '../escape.ttf'
    with pytest.raises(ValueError):
        sb.stage_binding(sb.StyleBinding(manifest, data, assets), tmp_path)
    assert not list(tmp_path.iterdir())


def test_scene_frozen_lineage_never_reads_active_style(tmp_path):
    style = load('legacy.json')
    scene = tmp_path / 'scenes/scene.py'
    scene.parent.mkdir()
    scene.write_text('this file must never execute')
    reference = {key: style[key] for key in ('artifactId', 'revision', 'contentHash')}
    project = {'scenes': [{'codePath': 'scenes/scene.py', 'styleCharterRef': reference}], 'activeStyleCharter': {'garbage': True}}
    (tmp_path / 'project.json').write_text(json.dumps(project))
    revision = tmp_path / 'planning/project-style/revisions' / style['artifactId'] / '0001.json'
    revision.parent.mkdir(parents=True)
    revision.write_text(json.dumps(style))
    binding = sb.scene_binding(scene)
    assert binding.manifest['styleRef'] == reference
    project['activeStyleCharter'] = {'different': 'active'}
    (tmp_path / 'project.json').write_text(json.dumps(project))
    assert sb.scene_binding(scene).identity == binding.identity
    style['content']['palette']['text'] = '#000000'
    revision.write_text(json.dumps(style))
    with pytest.raises(ValueError, match='integrity failure'):
        sb.scene_binding(scene)
    del project['scenes'][0]['styleCharterRef']
    (tmp_path / 'project.json').write_text(json.dumps(project))
    assert sb.scene_binding(scene) is None


@pytest.mark.parametrize('source,allowed', [('from evs_style import COLORS, LAYOUTS', True), ('from evs_style import COLORS as C', True), ('import evs_style', False), ('from evs_style import *', False), ('from evs_style import os', False), ('from .evs_style import COLORS', False), ('from other import COLORS', False)])
def test_bounded_import_surface(source, allowed):
    assert sb.binding_import_allowed(ast.parse(source).body[0]) == allowed
    assert 'COLORS: dict[str, Any]' in sb.binding_stub()


def saved_project(tmp_path, engine='manim'):
    style = load('native.json')
    reference = {key: style[key] for key in ('artifactId', 'revision', 'contentHash')}
    scene_path = f'scenes/fixture.{"py" if engine == "manim" else "html"}'
    project = {'id': style['projectId'], 'scenes': [{'id': 'scene_fixture', 'codePath': scene_path, 'styleCharterRef': reference, 'engineKind': engine}]}
    (tmp_path / 'project.json').write_text(json.dumps(project))
    path = tmp_path / scene_path
    path.parent.mkdir()
    path.write_text('raise RuntimeError("must never execute")')
    revision = tmp_path / 'planning/project-style/revisions/style_native/0001.json'
    revision.parent.mkdir(parents=True)
    revision.write_text(json.dumps(style))
    asset = tmp_path / 'assets/fonts/fixture.ttf'
    asset.parent.mkdir(parents=True)
    asset.write_bytes((FIXTURES / 'assets/fonts/fixture.ttf').read_bytes())
    return {'projectPath': str(tmp_path.resolve()), 'sceneId': 'scene_fixture', 'styleRef': reference, 'engineKind': engine}, project


def protocol(params, monkeypatch):
    from renderer_agent import agent
    monkeypatch.setenv('EVS_SKIP_GATE_WARMUP', '1')
    monkeypatch.setattr(subprocess, 'Popen', lambda *a, **kw: pytest.fail('Verification started a child'))
    output = io.StringIO()
    request = {'id': 'verify', 'method': 'verifyStyleBinding', 'params': params}
    assert validate('agent-message.schema.json', request)['valid'] == validate('style-binding-request.schema.json', params)['valid']
    assert agent.run(io.StringIO(json.dumps(request) + '\n'), output) == 0
    messages = [json.loads(line) for line in output.getvalue().splitlines()]
    assert len(messages) == 1
    assert validate('agent-message.schema.json', messages[0])['valid']
    return messages[0]


@pytest.mark.parametrize('engine', ['manim', 'html'])
def test_verify_protocol_matches_cross_process_result(engine, tmp_path, monkeypatch):
    params, _ = saved_project(tmp_path, engine)
    before = {p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    message = protocol(params, monkeypatch)
    assert message['event'] == 'completed'
    result = message['result']
    assert validate('style-binding-result.schema.json', result)['valid']
    assert result == load(f'verify-{engine}.result.json')
    assert sb.digest(result['bindingUtf8'].encode()) == result['manifest']['bindingHash']
    assert sb.digest(sb.canonical(result['manifest'])) == result['identity']
    after = {p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    assert after == before


@pytest.mark.parametrize('damage', ['extra', 'unbound', 'reference', 'scene', 'duplicate', 'engine', 'project', 'path', 'absolute', 'missing', 'artifact', 'asset'])
def test_verify_protocol_rejects_invalid_requests_and_integrity(damage, tmp_path, monkeypatch):
    params, project = saved_project(tmp_path)
    if damage == 'extra':
        params['codePath'] = 'somewhere.py'
    elif damage == 'unbound':
        del project['scenes'][0]['styleCharterRef']
    elif damage == 'reference':
        params['styleRef']['contentHash'] = '0' * 64
    elif damage == 'scene':
        params['sceneId'] = 'not_found'
    elif damage == 'duplicate':
        project['scenes'].append(deepcopy(project['scenes'][0]))
    elif damage == 'engine':
        params['engineKind'] = 'html'
    elif damage == 'project':
        project['id'] = 'different_project'
    elif damage == 'path':
        project['scenes'][0]['codePath'] = 'scenes/../escape.py'
    elif damage == 'absolute':
        params['projectPath'] = '.'
    elif damage == 'missing':
        (tmp_path / 'scenes/fixture.py').unlink()
    elif damage == 'artifact':
        path = tmp_path / 'planning/project-style/revisions/style_native/0001.json'
        style = json.loads(path.read_text())
        style['content']['tokens']['colors']['text'] = '#111111'
        path.write_text(json.dumps(style))
    else:
        (tmp_path / 'assets/fonts/fixture.ttf').write_bytes(b'corrupt')
    (tmp_path / 'project.json').write_text(json.dumps(project))
    message = protocol(params, monkeypatch)
    assert message['event'] == 'failed'
    assert message['error']['category'] == 'STYLE_BINDING_INVALID'
    assert len(message['error']['message']) <= 2048


@pytest.mark.parametrize('engine', ['manim', 'html'])
def test_request_and_result_schemas_are_closed(engine):
    request = load(f'verify-{engine}.request.json')
    result = load(f'verify-{engine}.result.json')
    assert validate('style-binding-request.schema.json', request)['valid']
    assert validate('style-binding-result.schema.json', result)['valid']
    for value, schema in [(request, 'style-binding-request.schema.json'), (result, 'style-binding-result.schema.json')]:
        value['unexpected'] = True
        assert not validate(schema, value)['valid']
    del request['unexpected']
    del request['engineKind']
    assert not validate('style-binding-request.schema.json', request)['valid']


def test_resource_bounds_are_enforced(tmp_path, monkeypatch):
    params, _ = saved_project(tmp_path)
    monkeypatch.setattr(sb, 'MAX_ASSET_BYTES', 1)
    with pytest.raises(ValueError, match='32 MiB'):
        sb.verify_style_binding(params)
    monkeypatch.setattr(sb, 'MAX_ASSET_BYTES', 1000)
    monkeypatch.setattr(sb, 'MAX_TOTAL_ASSET_BYTES', 1)
    with pytest.raises(ValueError, match='64 MiB'):
        sb.verify_style_binding(params)
    monkeypatch.setattr(sb, 'MAX_TOTAL_ASSET_BYTES', 1000)
    monkeypatch.setattr(sb, 'MAX_BINDING_BYTES', 1)
    with pytest.raises(ValueError, match='1 MiB'):
        sb.verify_style_binding(params)
    monkeypatch.setattr(sb, 'MAX_DOCUMENT_BYTES', 1)
    with pytest.raises(ValueError, match='8 MiB'):
        sb.verify_style_binding(params)


@pytest.mark.parametrize('relative', ['../font.ttf', '/etc/font.ttf', 'assets/fonts/../font.ttf', 'assets/fonts//font.ttf', 'assets/fonts/font.ttf?x', 'assets/fonts/font.ttf#x', 'assets/fonts/font.ttf:stream', 'assets/fonts/font.svg', 'assets/fonts/a\\font.ttf', 'https://example/font.ttf', 'assets/fonts/CON.ttf', 'assets/fonts/com1.ttf', 'assets/fonts/dir./font.ttf'])
def test_asset_paths_are_bounded(relative):
    style = load('native.json')
    style['content']['tokens']['assets'][0]['path'] = relative
    assert not validate('style-charter.schema.json', rehash(style))['valid']
    with pytest.raises(ValueError):
        sb.build_binding(style, 'manim', FIXTURES)


def test_actual_jsonl_subprocess_verifies_frozen_binding(tmp_path):
    params, _ = saved_project(tmp_path)
    request = {'id': 'verify', 'method': 'verifyStyleBinding', 'params': params}
    env = os.environ.copy()
    env['EVS_SKIP_GATE_WARMUP'] = '1'
    result = subprocess.run([sys.executable, '-m', 'renderer_agent'],
                            input=json.dumps(request) + '\n', text=True, encoding='utf-8',
                            capture_output=True, timeout=30, env=env)
    assert result.returncode == 0, result.stderr
    messages = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(messages) == 1
    assert messages[0]['event'] == 'completed'
    assert messages[0]['result'] == load('verify-manim.result.json')


def test_explicit_semantic_colors_reach_runtime_aliases():
    style = load('native.json')
    style['content']['tokens']['colors'].update(success='#00FF00', error='#FF0000', surface='#CCCCCC', muted='#999999')
    css = sb.build_binding(rehash(style), 'html', FIXTURES).data.decode()
    assert '--good: #00FF00;' in css
    assert '--bad: #FF0000;' in css
    assert '--panel: #CCCCCC;' in css
    assert '--dim: #999999;' in css


def test_staging_preflights_output_symlinks(tmp_path):
    binding = sb.build_binding(load('legacy.json'), 'manim', FIXTURES)
    outside = tmp_path / 'outside.py'
    outside.write_bytes(b'preserved')
    job = tmp_path / 'job'
    job.mkdir()
    try:
        (job / 'evs_style.py').symlink_to(outside)
    except OSError:
        pytest.skip('Host does not permit symlink creation')
    with pytest.raises(ValueError, match='staging path escapes'):
        sb.stage_binding(binding, job)
    assert outside.read_bytes() == b'preserved'
    assert not (job / 'style-binding.json').exists()


def test_staging_rebuild_replaces_scratch_bytes_preserves_retained_media(tmp_path):
    binding = sb.build_binding(load('legacy.json'), 'manim', FIXTURES)
    media = tmp_path / 'retained-preview.mp4'
    media.write_bytes(b'last successful media')
    job = tmp_path / 'job'
    job.mkdir()
    (job / 'evs_style.py').write_bytes(b'corrupt scratch binding')
    (job / 'style-binding.json').write_bytes(b'corrupt scratch manifest')
    invalid = sb.StyleBinding(binding.manifest, b'not the approved bytes', binding.assets)
    with pytest.raises(ValueError, match='integrity failure'):
        sb.stage_binding(invalid, job)
    assert (job / 'evs_style.py').read_bytes() == b'corrupt scratch binding'
    sb.stage_binding(binding, job)
    assert (job / 'evs_style.py').read_bytes() == binding.data
    assert media.read_bytes() == b'last successful media'


def test_unicode_and_numeric_canonical_fixture():
    fixture = load('python-canonical-roundtrip.json')
    assert sb.canonical(fixture['value']).decode() == fixture['canonicalUtf8']
    assert sb.digest(sb.canonical(fixture['value'])) == fixture['contentHash']
    assert '\\u' not in fixture['canonicalUtf8']


@pytest.mark.parametrize('version,grounded', [('phase7-v22-neutral-style', False), ('phase7-v23-gx-neutral-style', True), ('phase7-v25-gx-engine-guide', True), ('phase7-v1', False), ('phase7-v21-gx-required-api', True)])
def test_prompt_identity_schema_branches(version, grounded):
    reference = {'artifactId': 'artifact_fixture', 'revision': 1, 'contentHash': '0' * 64}
    proposal = {'schemaVersion': 2 if grounded else 1, 'proposalId': 'proposal_fixture', 'rootProposalId': 'proposal_fixture',
                'taskId': 'task_fixture', 'projectId': 'project_fixture', 'sceneId': 'scene_fixture',
                'baseCodeHash': '0' * 64, 'proposedCodeHash': '1' * 64, 'sourceCode': 'class Fixture(Scene): pass',
                'className': 'Fixture', 'summary': 'Fixture', 'assumptions': [], 'approvedArtifactRevisions': [reference] * 8,
                'producer': {'adapter': 'codex-cli', 'model': 'gpt-6.1-sol', 'promptTemplateVersion': version},
                'attempt': 0, 'status': 'needs_review', 'createdAt': '2026-12-26T00:00:00Z'}
    if grounded:
        proposal.update(engineIdentity={'engineId': 'manimgx', 'engineVersion': '0.10.0'},
                        apiEvidenceRefs=[{'bundleId': 'evidence_' + '0' * 24, 'contentHash': '0' * 64}],
                        apiCitations=[{'bundleId': 'evidence_' + '0' * 24, 'chunkId': 'chunk_' + '0' * 16, 'citationId': 'API_MANIMGX_' + '0' * 12}])
    verdict = validate('scene-code-proposal.schema.json', proposal)
    assert verdict['valid'], verdict
    proposal['schemaVersion'] = 1 if grounded else 2
    assert not validate('scene-code-proposal.schema.json', proposal)['valid']


@pytest.mark.parametrize('lexeme', ['1e-7', '1e-5', '1e16', '0.1', '0.15', '0.65', '1.0', '-0.0', '-0'])
@pytest.mark.parametrize('escaped', [False, True])
def test_style_only_source_number_compatibility(lexeme, escaped, tmp_path):
    params, _ = saved_project(tmp_path)
    path = tmp_path / 'planning/project-style/revisions/style_native/0001.json'
    style = load('native.json')
    # A legacy-free native style permits arbitrary finite layout numbers in [0,1].
    # Other finite numbers live in retained camera recipe metadata without changing tokens.
    style['content']['visualPreset'] = {'id': 'fractions-dark', 'name': 'Numeric fixture', 'version': '1',
        'manifestHash': '1' * 64, 'backgroundPath': 'assets/images/presets/fractions-dark/' + '1' * 64 + '/background.png',
        'backgroundHash': sb.digest(b'background'), 'renderRecipe': {'value': 123456789}, 'generationRules': 'Preserve Unicode caf\u00e9 \U0001f30d'}
    raw = json.dumps(style, ensure_ascii=escaped).replace('123456789', lexeme)
    path.write_text(raw, encoding='utf-8')
    parsed = sb._read_json(path)
    source_hash = sb.digest(sb._source_number_canonical(parsed['content']))
    raw = raw.replace(style['contentHash'], source_hash)
    path.write_text(raw, encoding='utf-8')
    params['styleRef']['contentHash'] = source_hash
    background = tmp_path / style['content']['visualPreset']['backgroundPath']
    background.parent.mkdir(parents=True)
    background.write_bytes(b'background')
    verified = sb._read_frozen_revision(tmp_path, params['styleRef'])
    binding = sb.build_binding(verified, 'manim', tmp_path)
    assert binding.manifest['styleRef'] == params['styleRef']
    assert path.read_text(encoding='utf-8') == raw
    if sb.digest(sb.canonical(verified['content'])) != source_hash:
        # No JSON field and no source-number subclass alone can bypass plain-dict verification.
        with pytest.raises(ValueError, match='integrity failure'):
            sb.build_binding(dict(verified), 'manim', tmp_path)
    verified['content']['tokens']['colors']['text'] = '#000000'
    verified['contentHash'] = sb.digest(sb.canonical(verified['content']))
    with pytest.raises(ValueError, match='integrity failure'):
        sb.build_binding(verified, 'manim', tmp_path)


@pytest.mark.parametrize('raw', ['{"content":{},"content":{}}', '{"n":NaN}', '{"n":Infinity}', '{"n":-Infinity}', '{"n":1e400}'])
def test_immutable_json_read_rejects_duplicate_keys_and_nonfinite(raw, tmp_path):
    path = tmp_path / 'style.json'
    path.write_text(raw)
    with pytest.raises(ValueError, match='Duplicate|Non-finite'):
        sb._read_json(path)


@pytest.mark.parametrize('damage', ['font-reference', 'duplicate-id', 'duplicate-path', 'layout-safe-frame', 'missing-color'])
def test_semantic_token_reference_errors(damage):
    content = load('native.json')['content']
    tokens = content['tokens']
    if damage == 'font-reference':
        tokens['typography']['body']['fontAsset'] = 'missingFont'
    elif damage == 'duplicate-id':
        tokens['assets'].append({**tokens['assets'][0], 'path': 'assets/fonts/another.ttf'})
    elif damage == 'duplicate-path':
        tokens['assets'].append({**tokens['assets'][0], 'id': 'anotherFont'})
    elif damage == 'layout-safe-frame':
        tokens['layouts']['diagram']['xMin'] = 0
    else:
        del tokens['colors']['background']
    with pytest.raises(ValueError, match='Unresolved|Duplicate|safe frame'):
        sb.resolve_tokens(content)


def test_shared_source_number_artifact_builds_with_verified_read(tmp_path):
    params, project = saved_project(tmp_path)
    reference = load('source-numbers.expected.json')['styleRef']
    params['styleRef'] = reference
    project['scenes'][0]['styleCharterRef'] = reference
    (tmp_path / 'project.json').write_text(json.dumps(project))
    path = tmp_path / 'planning/project-style/revisions/style_native/0001.json'
    raw = (FIXTURES / 'source-numbers.json').read_bytes()
    path.write_bytes(raw)
    source = sb._read_json(path)
    expected = load('source-numbers.expected.json')
    assert sb.STYLE_HASH_VERIFIER_VERSION == expected['verifierVersion']
    assert sb.digest(sb.canonical(source['content'])) == expected['parsedCanonicalHash']
    assert sb.digest(sb._source_number_canonical(source['content'])) == expected['sourceCanonicalHash']
    preset_path = source['content']['visualPreset']['backgroundPath']
    target = tmp_path / preset_path
    target.parent.mkdir(parents=True)
    target.write_bytes((FIXTURES / preset_path).read_bytes())
    result = sb.verify_style_binding(params)
    assert result['manifest']['styleRef'] == reference
    assert path.read_bytes() == raw


@pytest.mark.parametrize('engine', ['manim', 'html'])
@pytest.mark.parametrize('escaped', [False, True])
def test_rust_produced_numeric_unicode_fixture(engine, escaped, tmp_path):
    fixture_path = Path(__file__).resolve().parents[2] / 'apps/desktop/src-tauri/fixtures/style-source-numbers.rust.json'
    fixture = sb._read_json(fixture_path)
    assert fixture['verifier'] == sb.STYLE_HASH_VERIFIER_VERSION
    style = fixture['artifact']
    assert validate('style-charter.schema.json', style)['valid']
    assert sb._source_number_canonical(style['content']).decode() == fixture['canonicalContent']
    assert sb.digest(fixture['canonicalContent'].encode()) == style['contentHash']
    reference = {key: style[key] for key in ('artifactId', 'revision', 'contentHash')}
    revision = tmp_path / 'planning/project-style/revisions' / style['artifactId'] / '0001.json'
    revision.parent.mkdir(parents=True)
    raw = sb._source_number_canonical(style).decode()
    if escaped:
        raw = raw.replace('\u00c9', '\\u00c9').replace('\u0637', '\\u0637')
    revision.write_text(raw, encoding='utf-8')
    code_path = f'scenes/fixture.{"py" if engine == "manim" else "html"}'
    scene = tmp_path / code_path
    scene.parent.mkdir()
    scene.write_text('must never execute')
    (tmp_path / 'project.json').write_text(json.dumps({'id': style['projectId'], 'scenes': [
        {'id': 'fixture', 'codePath': code_path, 'styleCharterRef': reference, 'engineKind': engine}]}))
    result = sb.verify_style_binding({'projectPath': str(tmp_path.resolve()), 'sceneId': 'fixture', 'styleRef': reference, 'engineKind': engine})
    assert result['manifest']['styleRef'] == reference
    assert revision.read_text(encoding='utf-8') == raw
    assert sb.digest(result['bindingUtf8'].encode()) == result['manifest']['bindingHash']
    numeric_path = tmp_path / 'numbers.json'
    numeric_path.write_text('{"numbers":' + fixture['numberCasesCanonical'] + '}')
    assert sb._source_number_canonical(sb._read_json(numeric_path)['numbers']).decode() == fixture['numberCasesCanonical']
