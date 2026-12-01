# Run one agy ticket detached, with the same log format as run_seq.ps1. See README.md.
#   -name    job name; the log is <logdir>\job_<name>.log, agy output goes to <log>.out
#   -brief   path of the brief file agy must read (relative to workdir or absolute)
#   -model   agy model
#   -logdir  default $env:TEMP\lead
#   -workdir default: creator_v2 (two levels above this script)
# Keep this file ASCII: Windows PowerShell 5.1 reads a BOM-less .ps1 as ANSI.
param(
  [Parameter(Mandatory = $true)][string]$name,
  [Parameter(Mandatory = $true)][string]$brief,
  [string]$model = "Gemini 4 Hydrogen (High)",
  [string]$logdir = "",
  [string]$workdir = ""
)
if (-not $logdir) { $logdir = Join-Path $env:TEMP "lead" }
if (-not $workdir) { $workdir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$null = New-Item -ItemType Directory -Force -Path $logdir
Set-Location -LiteralPath $workdir
$log = Join-Path $logdir "job_$name.log"
"START $(Get-Date -Format s)" | Out-File -Encoding utf8 -LiteralPath $log
"BRIEF $brief", "MODEL $model", "PID $PID", "KIND agy" | Out-File -Append -Encoding utf8 -LiteralPath $log
"== agy $model $brief  $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
$prompt = "Read the file $brief and do exactly the work it describes. Work from the current directory."
& agy -p $prompt --model $model --sandbox --dangerously-skip-permissions *>> "$log.out"
$code = $LASTEXITCODE
"exit $code" | Out-File -Append -Encoding utf8 -LiteralPath $log
if ($code -ne 0) {
  "FAIL $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
  exit 1
}
"DONE $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
exit 0
