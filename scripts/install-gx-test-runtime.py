"""Provision only the app's pinned GX/support packages in a disposable acceptance venv."""
from pathlib import Path
import os
import re
import subprocess
import sys
import venv

root = Path(__file__).resolve().parents[1]
source = (root / "apps/desktop/src-tauri/src/python_runtime.rs").read_text(encoding="utf-8")
pins_block = re.search(r"const MANIMGX_PINS:.*?= &\[(.*?)\n\];", source, re.S).group(1)
pins = [f"{name}=={version}" for name, version in re.findall(r'\("([\w-]+)", "([^\"]+)"\)', pins_block) if os.name == "nt" or name != "colorama"]
support_block = re.search(r"const SUPPORT_PACKAGES:.*?= &\[(.*?)\n\];", source, re.S).group(1)
support = re.findall(r'"([^\"]+)"', support_block)
assert len(pins) in {17, 18} and "manimgx==0.1.1" in pins and len(support) == 4, "Runtime pins changed; review test provisioning."
destination = root / ".cache/gx-test-runtime"
venv.EnvBuilder(with_pip=True).create(destination)
python = destination / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
subprocess.run([str(python), "-m", "pip", "install", *pins, *support, "ty==0.0.89"], check=True)
print(f"MX_GX_PYTHON={python}")
