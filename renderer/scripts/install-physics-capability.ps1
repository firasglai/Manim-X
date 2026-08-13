param(
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"

if (-not $PythonPath) {
    $PythonPath = Join-Path $PSScriptRoot "..\..\.venv\Scripts\python.exe"
}

$resolvedPython = (Resolve-Path -LiteralPath $PythonPath).Path

& $resolvedPython -m pip install "pymunk==6.6.0" "shapely>=2.1,<3" "cffi>=1.15"
if ($LASTEXITCODE -ne 0) { throw "Failed to install the Manim Physics compatibility dependencies." }

& $resolvedPython -m pip install --no-deps "manim-physics==0.4.0"
if ($LASTEXITCODE -ne 0) { throw "Failed to install manim-physics 0.4.0." }

& $resolvedPython -c "import manim, manim_physics; from importlib import metadata; from manim_physics import Charge, ElectricField; assert manim.__version__ == '0.20.1'; assert metadata.version('manim-physics') == '0.4.0'; print('Manim Physics capability ready:', manim.__version__, metadata.version('manim-physics'), Charge.__name__, ElectricField.__name__)"
if ($LASTEXITCODE -ne 0) { throw "The Manim Physics compatibility probe failed." }
