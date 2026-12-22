$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = (Resolve-Path (Join-Path $root '.venv-phase04\Scripts\python.exe')).Path
Start-Process -FilePath $python -WorkingDirectory $root -ArgumentList @('-X','utf8','-u','-m','scripts.training.dashboard') -WindowStyle Normal -PassThru | Select-Object Id,ProcessName
