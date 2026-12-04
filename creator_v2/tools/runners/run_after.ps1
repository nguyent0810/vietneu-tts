# Wait for another job, then run python steps with run_seq.ps1. See README.md.
#   -waitlog  log of the job to wait for: waits until the file EXISTS and has a line starting
#             with DONE or FAIL. A missing log means "not started yet", never "finished"
#             (bug 30/11/2026: the follow-up job started at once because the log was not there yet).
#   -waitpid  also/instead wait until this process id has exited
#   -poll     seconds between checks (default 60)
#   -name, -stepstr, -logdir, -workdir, -python: passed to run_seq.ps1
# The steps run after DONE and after FAIL alike: check the waited log if that matters.
# Keep this file ASCII: Windows PowerShell 5.1 reads a BOM-less .ps1 as ANSI.
param(
  [string]$waitlog = "",
  [Parameter(Mandatory = $true)][string]$name,
  [Parameter(Mandatory = $true)][string]$stepstr,
  [string]$logdir = "",
  [int]$waitpid = 0,
  [int]$poll = 60,
  [string]$workdir = "",
  [string]$python = "",
  [int]$first = 1
)
if (-not $waitlog -and $waitpid -le 0) {
  Write-Error "run_after: give -waitlog and/or -waitpid"
  exit 2
}
if ($poll -lt 1) { $poll = 1 }
# A waiting job has a log too (no START, no DONE/FAIL), so jobs.py can show and resume it.
$ld = $logdir
if (-not $ld) { $ld = Join-Path $env:TEMP "lead" }
$null = New-Item -ItemType Directory -Force -Path $ld
$own = Join-Path $ld "job_$name.log"
"WAITING $(if ($waitlog) { $waitlog } else { "pid $waitpid" })", "STEPS $stepstr", "PID $PID", "KIND after" |
  Out-File -Encoding utf8 -LiteralPath $own
if ($waitlog) {
  while (-not ((Test-Path -LiteralPath $waitlog) -and
      (Select-String -LiteralPath $waitlog -Pattern '^(DONE|FAIL)' -Quiet))) {
    Start-Sleep -Seconds $poll
  }
}
if ($waitpid -gt 0) {
  while (Get-Process -Id $waitpid -ErrorAction SilentlyContinue) { Start-Sleep -Seconds $poll }
}
$pass = @{ name = $name; stepstr = $stepstr }
if ($logdir) { $pass.logdir = $logdir }
if ($workdir) { $pass.workdir = $workdir }
if ($python) { $pass.python = $python }
if ($first -gt 1) { $pass.first = $first }
& (Join-Path $PSScriptRoot "run_seq.ps1") @pass
exit $LASTEXITCODE
