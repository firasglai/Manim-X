"""Build the source-controlled preset data and local comparison gallery.

Run analyze-visual-presets.py first. This is authoring tooling, not a runtime
loader; no preset is activated or human approval forged by this script.
"""
from pathlib import Path
import hashlib
import html
import json
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "presets"


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def color_sample(path, box, predicate):
    rgb = np.asarray(Image.open(path).crop(box)).astype(int)
    mask = predicate(rgb)
    core = mask.copy()
    for dy, dx in [(1,0), (-1,0), (0,1), (0,-1)]:
        core &= np.roll(mask, (dy,dx), (0,1))
    pixels = rgb[core]
    if not len(pixels):
        raise ValueError(f"No interior pixels in {path} {box}")
    mode, count = Counter(map(tuple, pixels.tolist())).most_common(1)[0]
    return {"hex": "#" + "".join(f"{v:02X}" for v in mode), "rgb": mode, "modalCount": count, "interiorPixels": len(pixels), "frame": path.name, "crop": box}


def glyph(text, height, face="timesbd.ttf"):
    font = ImageFont.truetype(str(Path("C:/Windows/Fonts")/face), 400)
    box = font.getbbox(text)
    mask = Image.new("L", (box[2]-box[0], box[3]-box[1]))
    ImageDraw.Draw(mask).text((-box[0], -box[1]), text, fill=255, font=font)
    return mask.resize((round(mask.width*height/mask.height), height), Image.Resampling.LANCZOS)


def put(base, text, center, height, color, face="timesbd.ttf", glow=False, size=None):
    mask = glyph(text, height, face)
    if size:
        mask = mask.resize(size, Image.Resampling.LANCZOS)
    pos = (round(center[0]-mask.width/2), round(center[1]-mask.height/2))
    alpha = Image.new("L", base.size)
    alpha.paste(mask, pos)
    if glow:
        base.paste(color, (0,0), alpha.filter(ImageFilter.GaussianBlur(13)).point(lambda p: int(p*.5)))
    else:
        shadow = Image.new("L", base.size)
        shadow.paste(mask.filter(ImageFilter.MaxFilter(5)), (pos[0]+3, pos[1]+3))
        base.paste("#000000", (0,0), shadow)
    base.paste(color, (0,0), alpha)


def build(preset_id, light):
    folder = BASE/preset_id
    evidence = folder/"evidence"
    ref = Image.open(evidence/"frame-004.png").convert("RGB")
    rgb = np.asarray(ref).astype(int)
    mask = (rgb.min(2)>200) if not light else ((rgb[:,:,2]>150)&(rgb[:,:,0]<110)&(rgb[:,:,1]<110))
    mask[:350] = False
    mask[700:] = False
    ys, xs = np.where(mask)
    bounds = [int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)]
    white = lambda a: a.min(2)>220
    red = lambda a: (a[:,:,0]>200)&(a[:,:,1]<60)&(a[:,:,2]<60)
    blue = lambda a: (a[:,:,2]>180)&(a[:,:,0]<100)&(a[:,:,1]>70)&(a[:,:,1]<180)
    yellow = lambda a: (a[:,:,0]>200)&(a[:,:,1]>180)&(a[:,:,2]<60)
    green = lambda a: (a[:,:,1]>200)&(a[:,:,0]<100)&(a[:,:,2]<100)
    samples = {}
    if not light:
        for key, sec, crop, rule in [("text",4,bounds,white), ("comparison",12,(850,450,1050,670),yellow), ("red",36,(150,500,1600,1000),red), ("operation",84,(100,100,1100,1000),blue), ("common",132,(100,400,1800,1000),green)]:
            samples[key] = color_sample(evidence/f"frame-{sec:03}.png",crop,rule)
        colors = {k:v["hex"] for k,v in samples.items()}
        colors.update(background="#080808", guide="#232323")
    else:
        purple = lambda a: (a[:,:,2]>180)&(a[:,:,0]<110)&(a[:,:,1]<110)
        orange = lambda a: (a[:,:,0]>220)&(a[:,:,1]>60)&(a[:,:,1]<180)&(a[:,:,2]<80)
        samples["primary"] = color_sample(evidence/"frame-004.png",bounds,purple)
        samples["orange"] = color_sample(evidence/"frame-076.png",(200,50,1500,260),orange)
        samples["red"] = color_sample(evidence/"frame-060.png",(400,800,1500,1000),red)
        samples["blue"] = color_sample(evidence/"frame-020.png",(200,0,1700,350),blue)
        samples["yellow"] = color_sample(evidence/"frame-044.png",(200,350,1700,750),lambda a:(a[:,:,0]>200)&(a[:,:,1]>180)&(a[:,:,2]<100))
        samples["green"] = color_sample(evidence/"frame-100.png",(100,0,1800,400),lambda a:(a[:,:,1]>100)&(a[:,:,0]<80)&(a[:,:,2]<120))
        samples["pink"] = color_sample(evidence/"frame-012.png",(200,100,1700,650),lambda a:(a[:,:,0]>200)&(a[:,:,1]<100)&(a[:,:,2]>60)&(a[:,:,2]<200))
        samples["cyan"] = color_sample(evidence/"frame-102.png",(400,350,1400,800),lambda a:(a[:,:,0]<100)&(a[:,:,1]>170)&(a[:,:,2]>200))
        colors = {"background":"#F7F7F7", "text":"#080808", "guide":"#B9B9B9", "primary":samples["primary"]["hex"], "orange":samples["orange"]["hex"], "red":samples["red"]["hex"], "blue":"#308AFF", "green":"#159447", "cyan":"#40DBF4", "yellow":"#F0FF00", "pink":"#FF3A7D"}
        colors.update({key:value["hex"] for key,value in samples.items()})
    save(evidence/"measurements.json", {"coordinateSystem":"1920x1080 decoded RGB; top-left origin", "titleInkBounds":bounds, "titleInkHeightPercent":(bounds[3]-bounds[1])/10.8, "colorMethod":"Most common exact decoded RGB among 4-neighbor eroded foreground pixels. Video compression/color conversion can differ from source swatches.", "measuredColors":samples, "otherColors":"Other sidecar tokens are visually inferred targets; see ANALYSIS.md.", "background":"background.png preserves the opening texture; animated grid motion is not captured by a still plate."})
    tokens = [{"id":key,"label":key.capitalize(),"color":value} for key,value in colors.items() if key!="background"]
    sizes = [64,56,38,30,30,42,100,70] if not light else [54,54,42,28,34,54,70,48]
    ids = ["display","headline","body","caption","annotation","objectLabel","mathPrimary","mathSecondary"]
    roles = [{"id":rid, "fontFamily":"Times New Roman", "fontSize":size, "weight":"bold" if rid in ("display","headline") or light and rid in ("annotation","objectLabel") else "normal", "colorToken":"primary" if light and rid=="headline" else "text", "lineSpacing":1.05, "maxWidthPercent":88 if rid in ("display","headline","body") else 72} for rid,size in zip(ids,sizes)]
    # Sizes are Manim starting values, not decoded pixel sizes. Pixel bounds in
    # the sidecar are authoritative; an adapter must calibrate engine metrics.
    common = ["Use the exact package background asset; do not replace it with a flat fill or freshly designed grid.", "Keep a fixed frontal 16:9 stage. Resolve the preset manifest before scene planning.", "Use semantic colors consistently within each teaching comparison.", "Keep approved educational content authoritative; reference topic examples are not a curriculum."]
    rules = common + (["Use bold Times New Roman headings and labels, soft same-color glows, and regular serif connective prose.", "Use rounded photographic/example panels only when approved assets exist; do not reuse the source video's subject pictures as universal style assets.", "Center the term above its example, or show one large state-to-state arrow across the middle."] if light else ["Use Times New Roman Regular upright digits; italicize algebraic letters only. Avoid Computer Modern as an unnoticed substitute.", "Compose large fractions with independent numerator, denominator and a thin white rule so each can change color separately.", "Use blue for multiplication steps, green for an established common denominator, red for the demonstrated relation or highlighted term, and yellow for introductory attention. Preserve meaning within a scene.", "Keep the stage sparse: two large compared operands, one relation, and optionally a smaller derivation beneath."])
    charter = {
        "typography":{"fontFamily":"Times New Roman","headlineSize":sizes[1],"bodySize":sizes[2],"mathSize":sizes[6],"mathRenderer":"latex","roles":roles},
        "palette":{"background":colors["background"],"text":colors["text"],"accents":[v for k,v in colors.items() if k not in ("background","text","guide")],"tokens":tokens},
        "layout":{"safeMarginPercent":5,"rules":rules},
        "shapeLanguage":{"primaryStrokeWidth":3,"secondaryStrokeWidth":2,"guideStrokeWidth":1,"focalFillOpacity":1,"supportingFillOpacity":1,"dotRadius":.06,"arrowStrokeWidth":5 if light else 3,"maxArrowTipRatio":.18,"cornerRadius":.18 if light else 0,"rules":["Widths are initial engine units; calibrate to pixel recipes before claiming fidelity.", "White fraction bars are about 5-6 pixels at 1080p; backdrop lines belong to the background asset."] if not light else ["Example panels have rounded corners and subtle soft shadows/glow.", "The source uses supplied illustrations and photos, not wireframe-only science diagrams."]},
        "composition":{"density":"sparse","maxSimultaneousTextBlocks":4,"maxDominantObjects":2,"layerOrder":["background","guide","supporting","focal","annotation"],"cleanupPolicy":"transform","layouts":["central-demonstration","split-comparison","diagram-panel"],"rules":rules},
        "motionGrammar":{"recipes":["guided-reveal","parameter-morph","progressive-accumulation","object-transfer","reading-hold"],"revealSeconds":.65,"transitionSeconds":.5,"holdSeconds":2,"rateFunction":"smooth","continuityPolicy":"preserve-transform","rules":["Opening text reveals progressively left to right in approximately 0.5-0.75 seconds; preserve an intact readable endpoint.","Reveal one teaching step at a time; keep symbols or examples visible across the explanatory hold.","Fade out or relocate the previous group before the next comparison. Do not add decorative camera motion.","Timing values are inferred starting defaults from quarter-second strips, not recovered keyframes. Longer narration holds may exceed six seconds; the style field is only a minimum reading hold."]},
        "camera":["Fixed frontal full-stage composition. Do not introduce perspective, 3D camera travel or zooms on the teaching objects."],
        "pacing":["Reveal, explain, hold, then transform. Derivation may accumulate over several beats.","Do not infer narration duration from a single reference hold; use the approved scene plan."],
        "captions":["French learner-facing text follows the project language setting.","No permanent subtitle strip, logo or progress bar is part of either reference style."],
        "accessibility":["Preserve the reference palette but also convey comparisons with symbols, position and wording.","Do not shrink text to resolve overlap; simplify the current beat."]}
    save(folder/"style-charter.content.json",charter)
    source = json.loads((evidence/"source.json").read_text(encoding="utf-8"))
    font_files = []
    for fname in ["times.ttf","timesbd.ttf","timesi.ttf"]:
        p = Path("C:/Windows/Fonts")/fname
        font_files.append({"family":ImageFont.truetype(str(p),40).getname(),"fileName":fname,"sha256":sha(p),"bundled":False})
    recipe = {
        "referenceCanvas":{"width":1920,"height":1080,"aspectRatio":"16:9","sourceFps":25 if light else 30,"fpsPolicy":"Source cadence is evidence only. Runtime must keep its supported 24/30/60 export rates; do not introduce 25fps implicitly."},
        "background":{"asset":"background.png","fit":"stretch-to-reference-canvas","zIndex":-100,"opacity":1,"referenceTimeSeconds":0,"treatment":"full-frame fine light graph paper" if light else "coarse faint grid with black vignette","animatedInSource":True,"motionStatus":"Not reproduced. Opening plate is frozen; inspect motion sheets before implementing an animated background.","edits":[{"destinationBox":[478,593,500,629],"sourceBox":[478,540,500,576],"reason":"Remove tiny foreground tip present at time zero by copying one graph-paper period from above; no generative fill."}] if light else []},
        "fonts":{"primaryFamily":"Times New Roman","confidence":"Strong visual/raster candidate; original authoring font metadata unavailable.","files":font_files,"missingFontPolicy":"Report missing family; do not silently substitute another font and claim a clone."},
        "title":{"fontFamily":"Times New Roman","weight":"bold","sourceTimeSeconds":4,"inkBoundsPx":bounds,"widthPercent":(bounds[2]-bounds[0])/19.2,"heightPercent":(bounds[3]-bounds[1])/10.8,"color":colors["primary"] if light else colors["text"],"effect":{"kind":"same-color-glow" if light else "black-edge-shadow","radiusPx":13 if light else 2,"opacity":.5 if light else 1,"status":"visually inferred, not recovered effect settings"}},
        "math":{"numerals":"Times New Roman Regular (measured on dark reference)","variables":"Times-style italic (visual inference)","simpleFractions":"Separate font glyphs and horizontal rule; independently addressable numerator/denominator.","advancedMath":"Existing mathRenderer=latex is retained in the charter for compatibility. Exact Times-like equation metrics need engine-specific calibration; do not assume MathTex defaults match.","heroDigitInkHeightPx":215 if not light else None,"fractionPair":{"centersXPercent":[28.5,72],"barWidthPercent":21.5,"barThicknessPx":5,"status":"approximate layout from dark 36s frame; adapt per content"}},
        "layouts":[{"name":"centered-title","centerPercent":[50,49],"maxWidthPercent":88},{"name":"comparison","leftCenterPercent":[28,50],"relationCenterPercent":[50,50],"rightCenterPercent":[72,50]},{"name":"title-and-example","titleCenterPercent":[50,18],"exampleCenterPercent":[50,57],"maxExampleWidthPercent":58}],
        "limits":["Original font provenance and animation keyframes cannot be recovered from encoded MP4 metadata.","Background is a source-derived still; source grid motion and effects are not pixel-identical over time.","Illustrations, photos, video inserts and the closing infographic are lesson content; not extracted as reusable style dependencies.","No ManimGX or ManimCE render equivalence has been verified."]}
    save(folder/"render-recipe.json",recipe)
    instructions = f"""# {('Graph paper · Light science' if light else 'Graph paper · Dark mathematics')}

This is a reusable style definition, NOT an approved project artifact. Read
`manifest.json`, `style-charter.content.json`, `render-recipe.json` and
`ANALYSIS.md` together before planning a scene. Never mark a gate approved from
this package. Educational objectives come from the active project plan.

## Mandatory visual contract

""" + "\n".join("- "+r for r in rules) + """

## Planning and composition

- Bind the chosen package ID/version/hash into the eventual project style
  revision. Freeze it with the production gate; reuse it in later scene tasks.
- Declare the background as a copied project-relative asset in scene resources.
  The host must resolve IDs and copy verified files; the frontend never gets
  unrestricted filesystem access. No absolute source Downloads path in code.
- Calibrate native text sizes against render-recipe pixel boxes. Charter sizes
  are starting values, NOT a guarantee of font metrics in either engine.
- Use the selected engine's verified API only. No plugin, package installation,
  network asset fetch or code execution in the persistent agent.
- Use source frame examples as visual evidence, not text or mathematical content
  to repeat verbatim in unrelated lessons. Do not insert a reference frame into
  the rendered foreground as a shortcut for editable scene content.
- Require a native rendered calibration comparison before calling the output
  an exact clone. Report missing fonts/assets or unsupported effects openly.

## Existing scenes

Changing a preset creates a new project-style revision. Preserve existing code,
accepted media and exact style lineage. Restyle existing scenes only through
reviewable one-scene Modify tasks. The project selection/activation adapter is
not implemented by this package-authoring increment.
"""
    (folder/"GENERATION.md").write_text(instructions,encoding="utf-8")
    # A newly typeset calibration image, not a copied foreground/reference frame.
    calibration = Image.open(folder/"background.png").convert("RGB")
    title_text = "Changement d'état" if light else "Comparer des fractions"
    put(calibration,title_text,((bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2),bounds[3]-bounds[1],colors["primary"] if light else colors["text"],glow=light,size=(bounds[2]-bounds[0],bounds[3]-bounds[1]))
    calibration.save(folder/"title-calibration.png")
    preview = Image.open(folder/"background.png").convert("RGB")
    if light:
        put(preview,"Changements d'état",(960,180),100,colors["text"])
        put(preview,"Solide",(490,520),112,colors["text"])
        put(preview,"Liquide",(1410,520),112,colors["text"])
        d=ImageDraw.Draw(preview)
        d.line([(790,520),(1100,520)],fill=colors["red"],width=12)
        d.line([(1060,480),(1100,520),(1060,560)],fill=colors["red"],width=12)
        put(preview,"Fusion",(960,760),110,colors["orange"],glow=True)
    else:
        for x,n in [(550,"1"),(1370,"3")]:
            put(preview,n,(x,380),195,colors["text"],"times.ttf")
            ImageDraw.Draw(preview).line([(x-205,540),(x+205,540)],fill=colors["text"],width=5)
            put(preview,"4",(x,705),195,colors["red"],"times.ttf")
        put(preview,"<",(960,535),150,colors["red"],"times.ttf")
    preview.save(folder/"example.png")
    return {"id":preset_id,"name":"Graph paper · Light science" if light else "Graph paper · Dark mathematics","version":"1.0.0","status":"authored-reference-preset; native-fidelity-unverified","source":source["probe"]["format"]["filename"],"sourceSha256":source["sha256"],"styleCharterContent":"style-charter.content.json","renderRecipe":"render-recipe.json","generationInstructions":"GENERATION.md","analysis":"ANALYSIS.md","preview":"example.png","activation":"not-connected-to-project-runtime","requirements":["FR-083","FR-084","FR-086","FR-087","FR-088","FR-096","FR-097"]}


def finalize():
    catalog=[]
    for pid,light in [("fractions-dark",False),("matter-light",True)]:
        manifest=build(pid,light)
        folder=BASE/pid
        manifest["files"]=[{"path":p.relative_to(folder).as_posix(),"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(folder.rglob("*")) if p.is_file() and p.name!="manifest.json"]
        save(folder/"manifest.json",manifest)
        catalog.append({"id":pid,"version":manifest["version"],"manifest":f"{pid}/manifest.json","sha256":sha(folder/"manifest.json")})
    save(BASE/"catalog.json",{"schemaVersion":1,"presets":catalog})
    cards=[]
    for entry in catalog:
        pid=entry["id"]
        name=json.loads((BASE/pid/"manifest.json").read_text(encoding="utf-8"))["name"]
        cards.append(f'''<section><h2>{html.escape(name)}</h2><p>Source frame at 4s / newly typeset title / reusable composition example.</p><div class="grid"><figure><img src="{pid}/evidence/frame-004.png" alt="Source video at four seconds"><figcaption>Reference</figcaption></figure><figure><img src="{pid}/title-calibration.png" alt="Retypeset title calibration"><figcaption>Font calibration — frozen opening plate</figcaption></figure><figure><img src="{pid}/example.png" alt="New content using preset styling"><figcaption>New composition — Pillow preview, native render pending</figcaption></figure></div><p><a href="{pid}/ANALYSIS.md">Analysis</a> · <a href="{pid}/manifest.json">Preset manifest</a> · <a href="{pid}/evidence/font-comparison.jpg">Font comparison</a> · <a href="{pid}/evidence/overview-1.jpg">Reference contact sheet</a></p></section>''')
    (BASE/"index.html").write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Video visual presets — reference comparison</title><style>body{font:16px/1.6 system-ui;background:#151719;color:#eee;max-width:1600px;margin:40px auto;padding:0 24px}h1,h2{line-height:1.2}section{border-top:1px solid #555;padding:24px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}figure{margin:0}img{width:100%;aspect-ratio:16/9;object-fit:contain}figcaption,p{color:#bbb}a{color:#a8c9ff}</style><h1>Two source-derived visual presets</h1><p>Local authoring gallery. Project plan selection and background staging are implemented; native scene fidelity remains unverified. These comparisons are not proof of pixel-identical rendered animation.</p>'''+"".join(cards)+"</html>",encoding="utf-8")


if __name__=="__main__":
    finalize()
