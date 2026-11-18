"""Verify asset integrity, bounded paths and existing style schema offline."""
from pathlib import Path
import hashlib
import json
from PIL import Image
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "presets"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def bounded(root, value):
    path = root / value
    if Path(value).is_absolute() or ".." in Path(value).parts or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Unbounded package path {value}")
    if not path.is_file():
        raise ValueError(f"Missing file {path}")
    return path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    content_schema = read(ROOT/"schemas/style-charter.schema.json")["allOf"][1]["properties"]["content"]
    validator = Draft202012Validator(content_schema)
    count = 0
    catalog = read(BASE/"catalog.json")
    require({e["id"] for e in catalog["presets"]} == {"fractions-dark","matter-light"}, "Catalog identities")
    for entry in catalog["presets"]:
        manifest_path = bounded(BASE, entry["manifest"])
        require(digest(manifest_path)==entry["sha256"], "Catalog manifest hash mismatch")
        folder = manifest_path.parent
        manifest = read(manifest_path)
        require(manifest["id"]==entry["id"] and manifest["version"]==entry["version"], "Catalog lineage mismatch")
        paths = [f["path"] for f in manifest["files"]]
        require(len(paths)==len(set(paths)), "Duplicate manifest file")
        require(set(paths)=={p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and p.name!="manifest.json"}, "Untracked package file")
        for f in manifest["files"]:
            p = bounded(folder, f["path"])
            require(digest(p)==f["sha256"] and p.stat().st_size==f["bytes"], f"Asset integrity: {p}")
            count += 1
        style = read(bounded(folder,manifest["styleCharterContent"]))
        validator.validate(style)
        roles = style["typography"]["roles"]
        require(len({r["id"] for r in roles})==8, "Eight distinct typography roles required")
        tokens = {t["id"] for t in style["palette"]["tokens"]}
        require(all(r["colorToken"] in tokens for r in roles), "Unknown color token")
        for key in ("renderRecipe","generationInstructions","analysis","preview"):
            bounded(folder, manifest[key])
        recipe = read(folder/manifest["renderRecipe"])
        require(Image.open(bounded(folder, recipe["background"]["asset"])).size==(1920,1080), "Background size")
        source = read(folder/"evidence/source.json")
        require(source["sha256"]==manifest["sourceSha256"], "Source hash lineage")
        require(manifest["activation"]=="not-connected-to-project-runtime", "Do not claim runtime activation")
        for asset in ("title-calibration.png","example.png"):
            require(Image.open(folder/asset).size==(1920,1080), "Preview canvas size")
        print(f"PASS {entry['id']}: {len(paths)} hashed files; eight typography roles; existing style content schema; bounded assets")
    print(f"PASS catalog: 2 packages, {count} file hashes. Native rendering/fidelity not asserted.")


if __name__=="__main__":
    main()
