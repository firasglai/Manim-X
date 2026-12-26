"""Application-owned, data-only style adapters. Never import a scene or a binding."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from renderer_agent.planning.validation import validate

GENERATOR_VERSION = "evs-style-1"
FORMAT_VERSION = 1
LEGACY_MAPPING_VERSION = "legacy-style-1"
BINDING_MODULE = "evs_style"
BINDING_NAMES = frozenset({"COLORS", "TYPOGRAPHY", "SAFE_MARGINS", "LAYOUTS", "ASSETS"})
ROLES = ("display", "headline", "body", "caption", "annotation", "objectLabel", "mathPrimary", "mathSecondary")
MAX_ASSET_BYTES = 32 * 1024 * 1024
MAX_TOTAL_ASSET_BYTES = 64 * 1024 * 1024
MAX_BINDING_BYTES = 1024 * 1024
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024
STYLE_HASH_VERIFIER_VERSION = "style-source-numbers-1"


class _SourceFloat(float):
    def __new__(cls, lexeme: str):
        value = super().__new__(cls, lexeme)
        if not math.isfinite(value):
            raise ValueError("Non-finite style/project number.")
        value.lexeme = lexeme
        return value


class _SourceInt(int):
    def __new__(cls, lexeme: str):
        value = super().__new__(cls, lexeme)
        value.lexeme = lexeme
        return value


class _VerifiedStyle(dict):
    """Private immutable-read provenance; the snapshot detects any later mutation."""
    def __init__(self, value: dict[str, Any]):
        super().__init__(value)
        self._snapshot = digest(canonical(value))

    def intact(self) -> bool:
        return digest(canonical(self)) == self._snapshot


def _source_number_canonical(value: Any) -> bytes:
    """Sort keys/canonicalize strings; retain only numeric tokens from the saved JSON."""
    if isinstance(value, (_SourceFloat, _SourceInt)):
        return value.lexeme.encode('ascii')
    if isinstance(value, dict):
        return b'{' + b','.join(canonical(key) + b':' + _source_number_canonical(value[key]) for key in sorted(value)) + b'}'
    if isinstance(value, list):
        return b'[' + b','.join(_source_number_canonical(item) for item in value) + b']'
    return canonical(value)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate style/project JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"Non-finite style/project number: {value}")


def _read_json(path: Path) -> dict[str, Any]:
    if path.stat().st_size > MAX_DOCUMENT_BYTES:
        raise ValueError("Style/project document exceeds 8 MiB.")
    with path.open('rb') as stream:
        data = stream.read(MAX_DOCUMENT_BYTES + 1)
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("Style/project document exceeds 8 MiB.")
    value = json.loads(data.decode('utf-8-sig'), parse_float=_SourceFloat, parse_int=_SourceInt,
                       parse_constant=_invalid_constant, object_pairs_hook=_unique_object)
    if not isinstance(value, dict):
        raise ValueError("Style/project document must be an object.")
    return value


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def legacy_tokens(content: dict[str, Any]) -> dict[str, Any]:
    """Map immutable historical content in memory; never infer a missing safe margin."""
    try:
        palette = content["palette"]
        colors = {"background": palette["background"], "text": palette["text"], "primary": palette["accents"][0]}
        seen = set()
        for item in palette.get("tokens", []):
            if item["id"] in seen:
                raise ValueError(f"Duplicate legacy color role: {item['id']}")
            seen.add(item["id"])
            if item["id"] in {"background", "text", "primary"} and colors[item["id"]].lower() != item["color"].lower():
                raise ValueError(f"Conflicting legacy color role: {item['id']}")
            colors[item["id"]] = item["color"]
        typography = content["typography"]
        if typography.get("roles"):
            roles = {item["id"]: {key: value for key, value in item.items() if key != "id"} for item in typography["roles"]}
            if len(roles) != len(typography["roles"]):
                raise ValueError("Duplicate legacy typography role.")
        else:
            sizes = {"display": "headlineSize", "headline": "headlineSize", "mathPrimary": "mathSize", "mathSecondary": "mathSize"}
            roles = {role: {"fontFamily": typography["fontFamily"], "fontSize": typography[sizes.get(role, "bodySize")],
                            "weight": "normal", "colorToken": "text", "lineSpacing": 1.0, "maxWidthPercent": 100} for role in ROLES}
        margin = content["layout"]["safeMarginPercent"] / 100
        layouts = content.get("composition", {}).get("layouts", ["full-stage-trace"])
        return {"colors": colors, "typography": roles, "safeMargins": {edge: margin for edge in ("left", "right", "bottom", "top")},
                "layouts": {name: {"xMin": margin, "xMax": 1 - margin, "yMin": margin, "yMax": 1 - margin} for name in layouts}, "assets": []}
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"Unresolved legacy style role: {exc}") from exc


def resolve_tokens(content: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(content, dict):
        raise ValueError("Invalid style content.")
    if "tokenVersion" in content or "tokens" in content:
        if (not isinstance(content.get("tokenVersion"), int) or isinstance(content.get("tokenVersion"), bool)
                or content["tokenVersion"] != 1 or "tokens" not in content):
            raise ValueError("Unsupported or incomplete style token version.")
        tokens = content["tokens"]
    else:
        tokens = legacy_tokens(content)
    if not isinstance(tokens, dict) or not isinstance(tokens.get('typography'), dict):
        raise ValueError("Invalid style tokens: unresolved typography roles.")
    for role in ROLES:
        if role not in tokens.get("typography", {}):
            raise ValueError(f"Unresolved typography role: {role}")
    for role in ('background', 'text', 'primary'):
        if role not in tokens.get('colors', {}):
            raise ValueError(f"Unresolved semantic color role: {role}")
    result = validate("style-tokens.schema.json", tokens)
    if not result["valid"]:
        raise ValueError(f"Invalid style tokens: {result['errors']}")
    canonical(tokens)  # Reject non-finite Python numbers even outside a JSON transport.
    for role, value in tokens["typography"].items():
        if value["colorToken"] not in tokens["colors"]:
            raise ValueError(f"Unresolved typography color role: {role}.{value['colorToken']}")
        if value.get("fontAsset") and value["fontAsset"] not in {asset["id"] for asset in tokens["assets"] if asset["kind"] == "font"}:
            raise ValueError(f"Unresolved font asset role: {role}")
    margins = tokens["safeMargins"]
    for name, bounds in tokens["layouts"].items():
        if not (margins["left"] <= bounds["xMin"] < bounds["xMax"] <= 1 - margins["right"]
                and margins["bottom"] <= bounds["yMin"] < bounds["yMax"] <= 1 - margins["top"]):
            raise ValueError(f"Layout {name} exceeds the safe frame or is empty.")
    ids = [asset["id"] for asset in tokens["assets"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate style asset role.")
    paths = [asset["path"].casefold() for asset in tokens["assets"]]
    if len(paths) != len(set(paths)):
        raise ValueError("Duplicate style asset path.")
    return copy.deepcopy(tokens)


def _asset_bytes(root: Path, asset: dict[str, Any]) -> bytes:
    relative = asset["path"]
    # Schema validation and real-path containment are both required (including symlinks).
    if not re.fullmatch(r"assets/(?:fonts|images)/[A-Za-z0-9_./-]+", relative) or any(part in {".", "..", ""} for part in relative.split("/")):
        raise ValueError(f"Forbidden style asset path: {relative}")
    try:
        path = (root / relative).resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"Missing style asset: {asset['id']}") from exc
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Style asset escapes project: {asset['id']}")
    if path.stat().st_size > MAX_ASSET_BYTES:
        raise ValueError(f"Style asset exceeds 32 MiB: {asset['id']}")
    with path.open('rb') as stream:
        data = stream.read(MAX_ASSET_BYTES + 1)
    if len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"Style asset exceeds 32 MiB: {asset['id']}")
    if digest(data) != asset["contentHash"]:
        raise ValueError(f"Style asset integrity failure: {asset['id']}")
    return data


@dataclass(frozen=True)
class StyleBinding:
    manifest: dict[str, Any]
    data: bytes
    assets: dict[str, bytes]

    @property
    def identity(self) -> str:
        return digest(canonical(self.manifest))


def build_binding(style: dict[str, Any], engine_kind: str, root: Path) -> StyleBinding:
    if engine_kind not in {"manim", "html"}:
        raise ValueError("Unsupported style binding engine.")
    result = validate("style-charter.schema.json", style)
    if not result["valid"]:
        raise ValueError(f"Invalid style charter: {result['errors']}")
    content = style["content"]
    verified_read = isinstance(style, _VerifiedStyle) and style.intact()
    if isinstance(style, _VerifiedStyle) and not verified_read:
        raise ValueError("Frozen style revision integrity failure: verified read was mutated.")
    if style["status"] != "approved" or (digest(canonical(content)) != style["contentHash"] and not verified_read):
        raise ValueError("Frozen style revision integrity failure.")
    tokens = resolve_tokens(content)
    assets = list(tokens["assets"])
    if preset := content.get("visualPreset"):
        expected = f"assets/images/presets/{preset['id']}/{preset['manifestHash']}/background.png"
        if preset["backgroundPath"] != expected:
            raise ValueError("Frozen preset background identity mismatch.")
        assets.append({"id": "presetBackground", "kind": "background", "path": expected, "contentHash": preset["backgroundHash"]})
    if len({asset["id"] for asset in assets}) != len(assets):
        raise ValueError("Duplicate style asset role.")
    assets = sorted(assets, key=lambda item: item["id"])
    if len(assets) > 64:
        raise ValueError("Style binding exceeds 64 assets.")
    if len({asset["path"].casefold() for asset in assets}) != len(assets):
        raise ValueError("Duplicate style asset path.")
    asset_data = {}
    total = 0
    for asset in assets:
        data = _asset_bytes(root, asset)
        total += len(data)
        if total > MAX_TOTAL_ASSET_BYTES:
            raise ValueError("Style assets exceed 64 MiB total.")
        asset_data[asset['path']] = data
    if engine_kind == "manim":
        # Literal assignments only. No import, helper call, or dynamically supplied code.
        values = {"COLORS": tokens["colors"], "TYPOGRAPHY": tokens["typography"], "SAFE_MARGINS": tokens["safeMargins"],
                  "LAYOUTS": tokens["layouts"], "ASSETS": {asset["id"]: asset["path"] for asset in assets}}
        data = ("# Generated by EVS; normalized x-right/y-up coordinates.\n" + "".join(f"{key} = {repr(json.loads(canonical(value)))}\n" for key, value in values.items())).encode("utf-8")
    else:
        lines = [":root {"]
        # Verified against Papermorph d4b436b8 engine/book.css (see fixture contract).
        aliases = {"page": "background", "board": "background", "panel": "background",
                   "chalk": "text", "dim": "text", "faint": "text", "edge": "text",
                   "task": "primary", "quiz": "primary", "good": "primary", "bad": "primary",
                   "on-fill": "background", "rule": "background", "track": "background",
                   "track-ask": "background", "bar-edge": "background", "hover": "background", "veil": "background"}
        for alias, role in sorted(aliases.items()):
            # Explicit matching semantic roles take precedence over documented legacy fallbacks.
            semantic = {'good': 'success', 'bad': 'error', 'dim': 'muted', 'panel': 'surface',
                        'edge': 'border', 'on-fill': 'onFill'}.get(alias, alias)
            lines.append(f"  --{alias}: {tokens['colors'].get(semantic, tokens['colors'][role])};")
        lines.append(f"  --math-font: {json.dumps(tokens['typography']['mathPrimary']['fontFamily'])};")
        for name, color in sorted(tokens["colors"].items()):
            lines.append(f"  --evs-color-{name}: {color};")
        for name, role in sorted(tokens["typography"].items()):
            weight = {"normal": 400, "medium": 500, "semibold": 600, "bold": 700}[role['weight']]
            lines.extend([f"  --evs-font-{name}: {json.dumps(role['fontFamily'], ensure_ascii=False)};",
                          f"  --evs-size-{name}: {role['fontSize']}px;", f"  --evs-weight-{name}: {weight};",
                          f"  --evs-text-color-{name}: var(--evs-color-{role['colorToken']});",
                          f"  --evs-line-spacing-{name}: {role['lineSpacing']};",
                          f"  --evs-max-width-{name}: {role['maxWidthPercent']}%;"])
        for edge, value in sorted(tokens['safeMargins'].items()):
            lines.append(f"  --evs-margin-{edge}: {value * 100:.8f}%;")
        for asset in assets:
            lines.append(f"  --evs-asset-{asset['id']}: url(\"{asset['path']}\");")
        for name, bounds in sorted(tokens["layouts"].items()):
            # CSS y-down, kept separate from the normalized y-up source contract.
            for edge, value in {"left": bounds["xMin"], "top": 1 - bounds["yMax"], "width": bounds["xMax"] - bounds["xMin"], "height": bounds["yMax"] - bounds["yMin"]}.items():
                lines.append(f"  --evs-layout-{name}-{edge}: {value * 100:.8f}%;")
        lines.append("}\n")
        for name, role in sorted(tokens['typography'].items()):
            if role.get('fontAsset'):
                path = next(asset['path'] for asset in assets if asset['id'] == role['fontAsset'])
                weight = {"normal": 400, "medium": 500, "semibold": 600, "bold": 700}[role['weight']]
                lines.append(f"@font-face {{ font-family: {json.dumps(role['fontFamily'])}; src: url(\"{path}\"); font-weight: {weight}; }}\n")
        data = "\n".join(lines).encode("utf-8")
    if len(data) > MAX_BINDING_BYTES:
        raise ValueError("Style binding exceeds 1 MiB.")
    manifest = {"schemaVersion": 1, "styleRef": {key: style[key] for key in ("artifactId", "revision", "contentHash")},
                "engineKind": engine_kind, "formatVersion": FORMAT_VERSION, "generatorVersion": GENERATOR_VERSION,
                "compatibilityMapping": "native-1" if "tokenVersion" in content else LEGACY_MAPPING_VERSION,
                "bindingHash": digest(data), "assets": assets}
    result = validate("style-binding-manifest.schema.json", manifest)
    if not result["valid"]:
        raise ValueError(f"Invalid style binding manifest: {result['errors']}")
    return StyleBinding(manifest, data, asset_data)


def frozen_style(scene_path: Path) -> tuple[Path, dict[str, Any]] | None:
    root = scene_path.parent.parent.resolve()
    if not (root / "project.json").is_file():
        return None
    project = _read_json(root / "project.json")
    scene = next((item for item in project.get("scenes", []) if item.get("codePath") == scene_path.relative_to(root).as_posix()), None)
    reference = scene.get("styleCharterRef") if scene else None
    if reference is None:
        return None  # Explicit manual/legacy unbound branch; never use activeStyleCharter.
    return root, _read_frozen_revision(root, reference)


def _read_frozen_revision(root: Path, reference: dict[str, Any]) -> dict[str, Any]:
    if not validate("style-binding-manifest.schema.json", {"schemaVersion": 1, "styleRef": reference, "engineKind": "manim", "formatVersion": 1,
            "generatorVersion": GENERATOR_VERSION, "compatibilityMapping": LEGACY_MAPPING_VERSION, "bindingHash": "0" * 64, "assets": []})["valid"]:
        raise ValueError("Invalid frozen style reference.")
    path = (root / "planning/project-style/revisions" / reference["artifactId"] / f"{reference['revision']:04}.json").resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("Frozen style revision escapes project.")
    style = _read_json(path)
    if (style.get("artifactType") != "style-charter" or style.get("status") != "approved"
            or any(style.get(key) != value for key, value in reference.items())
            or reference['contentHash'] not in {digest(canonical(style["content"])), digest(_source_number_canonical(style["content"]))}):
        raise ValueError("Frozen style revision integrity failure.")
    return _VerifiedStyle(style)


def verify_style_binding(params: Any) -> dict[str, Any]:
    """Host-internal read-only proof; paths come from the saved scene, never the caller."""
    verdict = validate('style-binding-request.schema.json', params)
    if not verdict['valid']:
        raise ValueError(f"Invalid style binding verification request: {verdict['errors']}")
    root = Path(params['projectPath'])
    if not root.is_absolute() or root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError("Style verification requires the canonical project root.")
    project_path = root / 'project.json'
    if not project_path.resolve(strict=True).is_relative_to(root):
        raise ValueError("Project metadata escapes project root.")
    project = _read_json(project_path)
    scenes = project.get('scenes')
    if not isinstance(scenes, list) or len(scenes) > 10000:
        raise ValueError("Invalid or excessive project scene list.")
    matches = [item for item in scenes if isinstance(item, dict) and item.get('id') == params['sceneId']]
    if len(matches) != 1:
        raise ValueError("Style verification requires one exact saved scene ID.")
    scene = matches[0]
    if scene.get('styleCharterRef') != params['styleRef']:
        raise ValueError("Scene frozen style reference mismatch or unbound scene.")
    relative = scene.get('codePath')
    if not isinstance(relative, str) or not re.fullmatch(r'scenes/[A-Za-z0-9_-]+\.(?:py|html)', relative):
        raise ValueError("Invalid project-relative scene code path.")
    scene_path = (root / relative).resolve(strict=True)
    if not scene_path.is_relative_to(root) or not scene_path.is_file():
        raise ValueError("Scene code path escapes project root.")
    if scene.get('engineKind', 'manim') != params['engineKind']:
        raise ValueError("Scene style binding engine mismatch.")
    style = _read_frozen_revision(root, params['styleRef'])
    if project.get('id') != style.get('projectId'):
        raise ValueError("Frozen style project identity mismatch.")
    binding = build_binding(style, params['engineKind'], root)
    result = {'manifest': binding.manifest, 'bindingUtf8': binding.data.decode('utf-8'), 'identity': binding.identity}
    if not validate('style-binding-result.schema.json', result)['valid']:
        raise ValueError("Invalid style binding verification result.")
    return result


def scene_binding(scene_path: Path, engine_kind: str = "manim") -> StyleBinding | None:
    frozen = frozen_style(scene_path)
    return build_binding(frozen[1], engine_kind, frozen[0]) if frozen else None


def stage_binding(binding: StyleBinding, job_root: Path) -> None:
    result = validate("style-binding-manifest.schema.json", binding.manifest)
    if not result['valid'] or len(binding.data) > MAX_BINDING_BYTES or digest(binding.data) != binding.manifest['bindingHash']:
        raise ValueError("Style binding integrity failure.")
    expected = {asset['path']: asset for asset in binding.manifest['assets']}
    if (len(expected) != len(binding.manifest['assets'])
            or len({asset['id'] for asset in binding.manifest['assets']}) != len(expected)
            or set(expected) != set(binding.assets)):
        raise ValueError("Style binding asset manifest mismatch.")
    for relative, data in binding.assets.items():
        if digest(data) != expected[relative]['contentHash']:
            raise ValueError(f"Style asset integrity failure: {relative}")
    if any(len(data) > MAX_ASSET_BYTES for data in binding.assets.values()) or sum(map(len, binding.assets.values())) > MAX_TOTAL_ASSET_BYTES:
        raise ValueError("Style binding assets exceed byte bounds.")
    job_root.mkdir(parents=True, exist_ok=True)
    job_root = job_root.resolve()
    filename = "evs_style.py" if binding.manifest["engineKind"] == "manim" else "evs_style.css"
    # Preflight every destination, including existing symlinks, before writing any bytes.
    for relative in (filename, 'style-binding.json', *binding.assets):
        destination = job_root / relative
        if not destination.resolve().is_relative_to(job_root) or destination.is_symlink():
            raise ValueError(f"Style binding staging path escapes job: {relative}")
    (job_root / filename).write_bytes(binding.data)
    (job_root / "style-binding.json").write_bytes(canonical(binding.manifest))
    for relative, data in binding.assets.items():
        destination = job_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)


def binding_stub() -> str:
    """Application-owned static surface; no project data or generated module is executed."""
    return "from typing import Any\n" + "".join(f"{name}: dict[str, Any]\n" for name in sorted(BINDING_NAMES))


def binding_import_allowed(node: ast.Import | ast.ImportFrom) -> bool:
    return (isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == BINDING_MODULE
            and all(alias.name in BINDING_NAMES for alias in node.names))
