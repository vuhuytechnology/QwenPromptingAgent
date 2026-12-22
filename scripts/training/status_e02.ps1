param([switch]$Original)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$plan = if ($Original) { 'e02_long_v1.yaml' } else { 'e02_fast.yaml' }
$cfg = Get-Content -LiteralPath (Join-Path $root "configs\training\$plan") -Encoding UTF8
$run = (($cfg | Where-Object { $_ -match '^run_id: ' }) -split ' ', 2)[1]
$dir = Join-Path $root "experiments\E02_sft_qlora\$run"
$p = Get-Content -LiteralPath (Join-Path $dir 'progress.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$proc = Get-Process -Id $p.pid -ErrorAction SilentlyContinue
$alive = $false
if ($proc) {
    $unix = ([DateTimeOffset]$proc.StartTime).ToUnixTimeMilliseconds() / 1000.0
    $alive = [Math]::Abs($unix - $p.created) -lt 1.0
}
$recent = Get-Content -LiteralPath (Join-Path $dir 'metrics.jsonl') -Tail 30 -Encoding UTF8 |
    ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.status -eq 'training' -and $_.attempt -eq $p.attempt } |
    Select-Object -Last 20
[PSCustomObject]@{
    Run = $run
    ProcessAlive = $alive
    LastStatus = $p.status
    Updated = $p.at
    Step = $p.step
    MaxSteps = $p.planned_steps
    SamplesSeen = $p.seen
    LastCheckpoint = $p.last_checkpoint
    MicrobatchLimit = $p.microbatch | Select-Object -First 1
    TrainLossLatest = ($recent | Select-Object -Last 1).loss
    ValidationLoss = $p.validation_loss
    BestValidationStep = $p.best_step
    AverageStepSeconds = ($recent | Measure-Object -Property seconds -Average).Average
    PeakAllocatedMiB = $p.peak_mib
}
