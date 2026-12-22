param([switch]$Setup)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$python = Join-Path $root ".venv-phase05/Scripts/python.exe"
if ($Setup) {
    $base = (Resolve-Path (Join-Path $root ".venv-phase02/Scripts/python.exe")).Path
    if (!(Test-Path -LiteralPath $python)) {
        uv venv --offline --python $base (Join-Path $root ".venv-phase05")
        if ($LASTEXITCODE -ne 0) { throw "Cannot create the E03 environment" }
    }
    uv pip install --python $python --require-hashes --only-binary :all: -r (Join-Path $root "requirements/phase05-win-py311.lock")
    if ($LASTEXITCODE -ne 0) { throw "Cannot install the pinned FAISS wheel" }
    $shared = (Resolve-Path (Join-Path $root ".venv-phase02/Lib/site-packages")).Path
    $bridge = Join-Path $root ".venv-phase05/Lib/site-packages/phase02.pth"
    if ((Test-Path -LiteralPath $bridge) -and (Get-Content -Raw -LiteralPath $bridge).Trim() -ne $shared) {
        throw "Review existing phase02.pth before changing the shared package path"
    }
    [System.IO.File]::WriteAllText($bridge, $shared + [Environment]::NewLine, [Text.UTF8Encoding]::new($false))
    uv pip check --python $python
    if ($LASTEXITCODE -ne 0) { throw "Invalid E03 environment" }
    return
}
$env:PYTHONPATH = Join-Path $root "src"
$env:PYTHONUTF8 = "1"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:HF_HUB_DISABLE_TELEMETRY = "1"
$env:OMP_NUM_THREADS = "4"
$env:MKL_NUM_THREADS = "4"
$env:RAYON_NUM_THREADS = "4"
$OutputEncoding = [Text.UTF8Encoding]::new($false)
Push-Location -LiteralPath $root
try {
    if ($MyInvocation.ExpectingInput) {
        $input | & $python -u -m scripts.inference.e03
    } else {
        & $python -u -m scripts.inference.e03
    }
    if ($LASTEXITCODE -ne 0) { throw "E03 failed" }
} finally {
    Pop-Location
}
