param([switch]$WaitForEpoch,[switch]$Interactive)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = (Resolve-Path (Join-Path $root '.venv-phase04\Scripts\python.exe')).Path
$env:PYTHONPATH = Join-Path $root 'src'
$env:PYTHONUTF8 = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:TOKENIZERS_PARALLELISM = 'false'
$env:WANDB_DISABLED = 'true'
if ($Interactive -and $WaitForEpoch) { throw 'Choose interactive or benchmark' }
if ($Interactive) {
    Push-Location -LiteralPath $root
    try {
        if ($MyInvocation.ExpectingInput) {
            $OutputEncoding = [Text.UTF8Encoding]::new($false)
            $input | & $python -u -m scripts.inference.e02_latency --interactive
        } else {
            & $python -u -m scripts.inference.e02_latency --interactive
        }
        if ($LASTEXITCODE -ne 0) { throw 'E02 inference failed' }
    }
    finally { Pop-Location }
    return
}
$arguments = @('-u','-m','scripts.inference.e02_latency')
if ($WaitForEpoch) { $arguments += '--wait' }
$log = Join-Path $root ("logs\e02-latency-" + (Get-Date -Format 'yyyyMMdd-HHmmssfff'))
$proc = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err.log" -PassThru
[PSCustomObject]@{Launcher = $proc.Id; Output = "$log.log"; ErrorLog = "$log.err.log"}
