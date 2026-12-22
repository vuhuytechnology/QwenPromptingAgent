param(
    [ValidateSet('e00','e02','e03','e04')][string]$Arm = 'e04',
    [switch]$Evaluate
)
$ErrorActionPreference = 'Stop'
if ($Evaluate -and $PSBoundParameters.ContainsKey('Arm')) {
    throw 'Evaluate runs all four arms. Omit Arm.'
}
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$python = (Resolve-Path (Join-Path $root '.venv-phase04/Scripts/python.exe')).Path
$paths = @('src','.venv-phase04/Lib/site-packages','.venv-phase05/Lib/site-packages','.venv-phase02/Lib/site-packages')
$env:PYTHONPATH = ($paths | ForEach-Object { (Resolve-Path (Join-Path $root $_)).Path }) -join ';'
$env:PYTHONUTF8 = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:TOKENIZERS_PARALLELISM = 'true'
$env:RAYON_NUM_THREADS = '4'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
$OutputEncoding = [Text.UTF8Encoding]::new($false)
Push-Location -LiteralPath $root
try {
    if ($Evaluate) {
        & $python -u -m scripts.inference.e04 --evaluate
    } elseif ($MyInvocation.ExpectingInput) {
        $input | & $python -u -m scripts.inference.e04 --arm $Arm.ToLowerInvariant()
    } else {
        & $python -u -m scripts.inference.e04 --arm $Arm.ToLowerInvariant()
    }
    if ($LASTEXITCODE -ne 0) { throw 'E04 failed' }
} finally {
    Pop-Location
}
