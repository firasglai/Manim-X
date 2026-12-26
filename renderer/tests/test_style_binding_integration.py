"""H1 frozen lineage, bounded imports and real isolated preset controls."""
import json
from pathlib import Path

import pytest

from renderer_agent.planning import style_bindings as bindings
from renderer_agent.rendering import RenderRequest, RenderMode, compute_render_hash, RenderController
from renderer_agent.rendering.style_inputs import StyleBindingFailure
from renderer_agent.jobs import cached_render, parse_job
from renderer_agent.static_gate import run_gate, import_allowlist_for
from renderer_agent.engine_selection import ENGINES
from renderer_agent.template_validation import validate_template_scene

ROOT = Path(__file__).resolve().parents[2]
CODE = '''from manim import *
from evs_style import COLORS, TYPOGRAPHY, SAFE_MARGINS, ASSETS
class Control(Scene):
    def construct(self):
        self.camera.background_color = COLORS['background']
        self.camera.background_image = ASSETS['presetBackground']
        self.camera.init_background()
        role = TYPOGRAPHY['headline']
        title = Text('Style 1/2', font=role['fontFamily'], font_size=role['fontSize'], weight=role['weight'].upper(), color=COLORS[role['colorToken']])
        title.shift(UP * SAFE_MARGINS['top'] * config.frame_height)
        self.add(title)
        self.wait(0.2)
'''


def project(tmp_path, preset='fractions-dark'):
    root = tmp_path / preset
    scene = root / 'scenes/control.py'
    scene.parent.mkdir(parents=True)
    scene.write_text(CODE, encoding='utf-8')
    content = json.loads((ROOT / 'presets' / preset / 'style-charter.content.json').read_text('utf-8'))
    background = (ROOT / 'presets' / preset / 'background.png').read_bytes()
    relative = f'assets/images/presets/{preset}/' + 'a'*64 + '/background.png'
    asset = root / relative
    asset.parent.mkdir(parents=True)
    asset.write_bytes(background)
    content['visualPreset'] = {'id': preset, 'name':preset, 'version':'1.1.0', 'manifestHash':'a'*64, 'backgroundPath':relative, 'backgroundHash':bindings.digest(background),
                              'renderRecipe':json.loads((ROOT/'presets'/preset/'render-recipe.json').read_text('utf-8')), 'generationRules':'Use the frozen tokens.'}
    ref = {'artifactId':'artifact_style', 'revision':1, 'contentHash':bindings.digest(bindings.canonical(content))}
    style = json.loads((ROOT/'schemas/fixtures/style-bindings/legacy.json').read_text('utf-8'))
    style.update({**ref, 'artifactType':'style-charter', 'status':'approved', 'content':content})
    revision = root / 'planning/project-style/revisions/artifact_style/0001.json'
    revision.parent.mkdir(parents=True)
    revision.write_text(json.dumps(style), encoding='utf-8')
    metadata = {'scenes':[{'id':'scene_1', 'codePath':'scenes/control.py', 'styleCharterRef':ref}]}
    (root / 'project.json').write_text(json.dumps(metadata), encoding='utf-8')
    request = RenderRequest(scene, 'Control', root / 'jobs', job_id='control', timeout_seconds=180)
    job = parse_job('request', {'projectPath':str(root), 'sceneId':'scene_1', 'codePath':str(scene), 'className':'Control', 'mode':'preview', 'jobId':'control'})
    return root, scene, asset, request, job


@pytest.mark.parametrize('mode', [RenderMode.PREVIEW, RenderMode.FINAL])
def test_cache_verifies_and_stages_before_hit_and_retains_media(tmp_path, monkeypatch, mode):
    from dataclasses import replace
    root, scene, asset, request, job = project(tmp_path)
    request = replace(request, mode=mode)
    job.mode = mode
    original = compute_render_hash(CODE, request)
    file = root / 'project.json'
    metadata = json.loads(file.read_text())
    metadata['scenes'][0]['lastRenderHash' if mode == RenderMode.PREVIEW else 'finalRenderHash'] = original
    later_background = root / ('assets/images/presets/matter-light/' + 'f'*64 + '/background.png')
    later_background.parent.mkdir(parents=True)
    later_background.write_bytes((ROOT/'presets/matter-light/background.png').read_bytes())
    later_style = json.loads((root/'planning/project-style/revisions/artifact_style/0001.json').read_text('utf-8'))
    later_style['artifactId'] = 'artifact_later_style'
    later_style['content'] = json.loads((ROOT/'presets/matter-light/style-charter.content.json').read_text('utf-8'))
    later_font = root/'assets/fonts/later-font.ttf'
    later_font.parent.mkdir(parents=True)
    later_font.write_bytes(b'unrelated approved font asset')
    later_style['content']['tokens']['assets'].append({'id':'laterFont', 'kind':'font', 'path':'assets/fonts/later-font.ttf', 'contentHash':bindings.digest(later_font.read_bytes())})
    later_style['content']['tokens']['typography']['headline']['fontAsset'] = 'laterFont'
    later_style['content']['visualPreset'] = {'id':'matter-light', 'name':'Matter light', 'version':'1.1.0', 'manifestHash':'f'*64,
        'backgroundPath':later_background.relative_to(root).as_posix(), 'backgroundHash':bindings.digest(later_background.read_bytes()),
        'renderRecipe':json.loads((ROOT/'presets/matter-light/render-recipe.json').read_text('utf-8')), 'generationRules':'Use frozen tokens.'}
    later_style['contentHash'] = bindings.digest(bindings.canonical(later_style['content']))
    later_revision = root/'planning/project-style/revisions/artifact_later_style/0001.json'
    later_revision.parent.mkdir(parents=True)
    later_revision.write_text(json.dumps(later_style))
    metadata['activeStyleCharter'] = {key:later_style[key] for key in ('artifactId','revision','contentHash')}
    file.write_text(json.dumps(metadata))
    assert compute_render_hash(CODE, request) == original
    dynamic_code = CODE + '\ndef load_other_image(path):\n    return ImageMobject(path)\n'
    dynamic_before = compute_render_hash(dynamic_code, request)
    later_background.write_bytes(later_background.read_bytes() + b'changed unused package')
    assert compute_render_hash(dynamic_code, request) != dynamic_before
    assert compute_render_hash(CODE, request) == original
    destination = root / 'renders' / ('previews' if mode == RenderMode.PREVIEW else 'final') / 'scene_1.mp4'
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b'retained successful media' * 10)
    monkeypatch.setattr('renderer_agent.jobs.probe_media_duration_ms', lambda _: 200)
    assert cached_render(job, request)['cached']
    assert (request.output_root / 'control-style-inputs/evs_style.py').exists()
    # Unsupported generators fail validation rather than borrowing an old identity.
    with monkeypatch.context() as patch:
        patch.setattr(bindings, 'GENERATOR_VERSION', 'changed-generator')
        with pytest.raises(StyleBindingFailure):
            compute_render_hash(CODE, request)
    asset.write_bytes(b'corrupt')
    with pytest.raises(StyleBindingFailure, match='integrity'):
        cached_render(job, request)
    assert destination.read_bytes() == b'retained successful media' * 10


@pytest.mark.parametrize('statement', ['import evs_style', 'from evs_style import *', 'from evs_style import arbitrary', 'from evs_style.module import COLORS', 'from .evs_style import COLORS', 'from . import evs_style'])
def test_binding_imports_are_bounded_everywhere(statement):
    code = 'from manim import *\n' + statement + '\nclass Control(Scene):\n    def construct(self):\n        self.wait(0.2)\n'
    assert not validate_template_scene(code, 'Control')['valid']
    assert run_gate(code, 'Control', type_check=False, engine=ENGINES['manim-ce'], import_allowlist=import_allowlist_for(ENGINES['manim-ce'])).blocked


def test_named_constants_use_safe_static_surface():
    assert validate_template_scene(CODE, 'Control')['valid']
    result = run_gate(CODE, 'Control', engine=ENGINES['manim-ce'], import_allowlist=import_allowlist_for(ENGINES['manim-ce']))
    assert not result.blocked, result.document
    assert result.document['stages']['typeCheck']['state'] == 'completed'


@pytest.mark.parametrize('preset', ['fractions-dark', 'matter-light'])
def test_real_isolated_preset_control(tmp_path, preset):
    root, scene, asset, request, job = project(tmp_path, preset)
    result = RenderController().render(request)
    assert result.status == 'completed', result
    assert Path(result.video_path).stat().st_size > 0
    assert result.render_hash == compute_render_hash(CODE, request)


@pytest.mark.parametrize('preset', ['fractions-dark', 'matter-light'])
def test_real_isolated_preset_image_mobject_control(tmp_path, preset):
    root, scene, asset, request, job = project(tmp_path, preset)
    source = CODE.replace("        self.camera.background_image = ASSETS['presetBackground']\n        self.camera.init_background()",
                          "        bg = ImageMobject(ASSETS['presetBackground']).stretch_to_fit_width(config.frame_width).stretch_to_fit_height(config.frame_height)\n        self.add(bg)")
    scene.write_text(source, encoding='utf-8')
    result = RenderController().render(request)
    assert result.status == 'completed', result
    assert Path(result.video_path).stat().st_size > 0


def test_composer_requires_token_references_and_preserves_frozen_followup(tmp_path):
    from renderer_agent.planning.composer import build_scene_code_prompt, materialize_scene_code, ComposerFailure
    root, scene, asset, request, job = project(tmp_path)
    style = json.loads((root/'planning/project-style/revisions/artifact_style/0001.json').read_text('utf-8'))
    artifacts = [{'artifactId':f'artifact_{i}', 'revision':1, 'contentHash':f'{i:064x}', 'status':'approved'} for i in range(7)] + [style]
    params = {'taskId':'task_control', 'projectId':'project_1', 'operation':'modify', 'targetSceneId':'scene_1',
              'durationSeconds':0.2, 'currentArtifacts':artifacts, 'currentSource':CODE, 'baseCodeHash':'a'*64,
              'workflowMode':'code-follow-up'}
    prompt = json.loads(build_scene_code_prompt(params))
    assert prompt['styleBindingContract']['styleRef']['contentHash'] == style['contentHash']
    output = {'sourceCode':CODE, 'summary':'Bound control.', 'assumptions':[]}
    proposal, _ = materialize_scene_code(params, output)
    assert proposal['sourceCode'] == CODE
    with pytest.raises(ComposerFailure, match='reference bound'):
        materialize_scene_code(params, {**output, 'sourceCode':'from manim import *\nclass Control(Scene):\n    def construct(self):\n        self.wait(0.2)\n'})
    with pytest.raises(ComposerFailure, match='instead of copying'):
        materialize_scene_code(params, {**output, 'sourceCode':CODE.replace("COLORS['background']", repr(style['content']['tokens']['colors']['background']))})


@pytest.mark.parametrize('failure', ['missing-style', 'changed-style', 'missing-asset'])
def test_frozen_input_integrity_failure_prevents_child_and_preserves_media(tmp_path, monkeypatch, failure):
    root, scene, asset, request, job = project(tmp_path)
    retained = root / 'retained.mp4'
    retained.write_bytes(b'previous-success')
    revision = root/'planning/project-style/revisions/artifact_style/0001.json'
    if failure == 'missing-style':
        revision.unlink()
    elif failure == 'missing-asset':
        asset.unlink()
    else:
        style = json.loads(revision.read_text('utf-8'))
        style['content']['tokens']['colors']['primary'] = '#FFFFFF'
        revision.write_text(json.dumps(style))
    monkeypatch.setattr('renderer_agent.rendering.engine._start_process', lambda *args: pytest.fail('Started child with invalid frozen inputs'))
    result = RenderController().render(request)
    assert result.status == 'failed'
    assert result.error.category == 'MISSING_ASSET'
    assert result.error.evidence['phase'] == 'style-binding'
    assert retained.read_bytes() == b'previous-success'


def test_bound_token_and_asset_identity_changes_miss_and_ordinary_assets_remain_inputs(tmp_path):
    root, scene, asset, request, job = project(tmp_path)
    original = compute_render_hash(CODE, request)
    ordinary = root / 'assets/images/diagram.png'
    ordinary.write_bytes(b'ordinary asset')
    with_asset = compute_render_hash(CODE, request)
    assert with_asset != original
    ordinary.write_bytes(b'changed ordinary asset')
    assert compute_render_hash(CODE, request) != with_asset
    revision = root/'planning/project-style/revisions/artifact_style/0001.json'
    style = json.loads(revision.read_text('utf-8'))
    style['content']['tokens']['colors']['primary'] = '#ABCDEF'
    style['contentHash'] = bindings.digest(bindings.canonical(style['content']))
    revision.write_text(json.dumps(style))
    metadata = json.loads((root/'project.json').read_text())
    metadata['scenes'][0]['styleCharterRef']['contentHash'] = style['contentHash']
    (root/'project.json').write_text(json.dumps(metadata))
    assert compute_render_hash(CODE, request) != original


@pytest.mark.parametrize('corrupt', ['binding-bytes', 'asset-bytes'])
def test_corrupt_generated_binding_fails_staging_before_cache_reuse(tmp_path, monkeypatch, corrupt):
    from dataclasses import replace
    root, scene, asset, request, job = project(tmp_path)
    binding = bindings.scene_binding(scene)
    if corrupt == 'binding-bytes':
        binding = replace(binding, data=b'raise RuntimeError("must never execute")')
    else:
        binding = replace(binding, assets={path:b'corrupt' for path in binding.assets})
    retained = root/'retained.mp4'
    retained.write_bytes(b'old successful output')
    monkeypatch.setattr('renderer_agent.rendering.style_inputs.scene_binding', lambda _:binding)
    with pytest.raises(StyleBindingFailure, match='integrity'):
        cached_render(job, request)
    assert retained.read_bytes() == b'old successful output'
