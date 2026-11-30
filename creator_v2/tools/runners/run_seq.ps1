# Run python steps one after another, detached from the calling session. See README.md.
#   -name     job name; the log is <logdir>\job_<name>.log
#   -stepstr  python argument strings separated by ";" (each is passed to python as-is)
#   -logdir   default $env:TEMP\lead
#   -workdir  default: creator_v2 (two levels above this script)
#   -python   default: <workdir>\.venv\Scripts\python.exe, else "python" from PATH
# Keep this file ASCII: Windows PowerShell 5.1 reads a BOM-less .ps1 as ANSI.
param(
  [Parameter(Mandatory = $true)][string]$name,
  [Parameter(Mandatory = $true)][string]$stepstr,
  [string]$logdir = "",
  [string]$workdir = "",
  [string]$python = ""
)
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
if (-not $logdir) { $logdir = Join-Path $env:TEMP "lead" }
if (-not $workdir) { $workdir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
if (-not $python) {
  $python = Join-Path $workdir ".venv\Scripts\python.exe"
  if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
}
$null = New-Item -ItemType Directory -Force -Path $logdir
Set-Location -LiteralPath $workdir
$log = Join-Path $logdir "job_$name.log"
"START $(Get-Date -Format s)" | Out-File -Encoding utf8 -LiteralPath $log
# metadata for tools/runners/jobs.py (status / resume after a reboot)
"STEPS $stepstr", "PID $PID", "KIND seq" | Out-File -Append -Encoding utf8 -LiteralPath $log
$steps = $stepstr -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ }
foreach ($s in $steps) {
  "== $s  $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
  $code = 1
  try {
    $p = Start-Process -FilePath $python -ArgumentList $s -NoNewWindow -PassThru `
      -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err" -ErrorAction Stop
    $null = $p.Handle  # without this ExitCode is empty after WaitForExit
    $p.WaitForExit()
    $code = $p.ExitCode
    Get-Content -LiteralPath "$log.out", "$log.err" -Encoding utf8 | Select-Object -Last 15 |
      Out-File -Append -Encoding utf8 -LiteralPath $log
  } catch {
    "could not start step: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 -LiteralPath $log
  }
  "exit $code" | Out-File -Append -Encoding utf8 -LiteralPath $log
  if ($code -ne 0) {
    "FAIL $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
    exit 1
  }
}
"DONE $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
exit 0
