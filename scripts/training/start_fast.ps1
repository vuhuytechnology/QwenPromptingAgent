param([switch]$Resume, [switch]$EpochOne)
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
$log = Join-Path $root ("logs\e02-fast-" + (Get-Date -Format 'yyyyMMdd-HHmmssfff'))
$arguments = @('-u','-m','scripts.training.e02_fast')
if ($EpochOne) { $arguments = @('-u','-m','scripts.training.epoch_one') }
elseif ($Resume) { $arguments += '--resume' }
$process = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err.log" -PassThru
[PSCustomObject]@{Launcher = $process.Id; Output = "$log.log"; ErrorLog = "$log.err.log"}
