"""Collect retained local native H7 reports; never generates pass results."""
import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
reports = root / ".cache/h7-native"
def read(name):
    return json.loads((reports / name).read_text(encoding="utf-8"))
context = read("index.json")
html = read("html-results.json")
result = {"platform":"Windows AMD64","python":context["python"],"ffmpeg":context["ffmpeg"],
          "renderer":context["renderer"],"html":html,
          "htmlUnchangedDurationControl":[case for case in html if case["targetSeconds"] == case["sourceSeconds"]],
          "manim":read("manim-results.json"),"manimContentControl":read("content-results.json"),
          "nativeCancellation":read("cancel-results.json"),
          "limits":["Native ManimCE 0.22.0 only; no native ManimGX claim", "This matrix uses synthetic unbound-style controls; the preset-style fit is a separate host test", "No desktop-window click acceptance or macOS claim", "Post-H6 lesson ownership remains downstream pending"]}
(root / "docs/evidence/h7-native-outcomes.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
