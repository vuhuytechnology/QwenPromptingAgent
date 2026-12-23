param(
    [int]$Port = 8501,
    [switch]$Headless
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$py08 = (Resolve-Path (Join-Path $root '.venv-phase08\Scripts\python.exe')).Path
$site04 = (Resolve-Path (Join-Path $root '.venv-phase04\Lib\site-packages')).Path
$app = (Resolve-Path (Join-Path $root 'frontend\app.py')).Path

$env:PYTHONPATH = "$(Join-Path $root 'src');$root;$site04"
$env:PYTHONUTF8 = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:TOKENIZERS_PARALLELISM = 'false'
$env:WANDB_DISABLED = 'true'
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = 'false'

$argsList = @(
    '-m', 'streamlit', 'run', $app,
    '--server.address', '127.0.0.1',
    '--server.port', "$Port",
    '--server.fileWatcherType', 'none',
    '--browser.gatherUsageStats', 'false',
    '--logger.level', 'warning'
)
if ($Headless) {
    $argsList += @('--server.headless', 'true')
}

Push-Location -LiteralPath $root
try {
    & $py08 @argsList
    if ($LASTEXITCODE -ne 0) { throw "Streamlit exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
