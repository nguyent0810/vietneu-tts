# Run python steps one after another, detached from the calling session. See README.md.
#   -name     job name; the log is <logdir>\job_<name>.log
#   -stepstr  python argument strings separated by ";" (each is passed to python as-is)
#   -logdir   default $env:TEMP\lead
#   -workdir  default: creator_v2 (two levels above this script)
#   -python   default: <workdir>\.venv\Scripts\python.exe, else "python" from PATH
#   -first    index of the first step in the ORIGINAL chain (default 1; jobs.py resume passes it so
#             the per-step output files of the earlier run are not overwritten)
# Step modifiers (prefix, any order, before the python arguments):
#   retry<N>:  rerun a failing step up to N more times, waiting 60, 120, 240, 240... s between tries
#   ?          soft step: if it still fails, log SOFTFAIL and carry on with the next step
#   e.g. -stepstr "retry2:? tools/x.py a;tools/y.py b"
# Output: the FULL output of step i (1-based) is kept in <logdir>\job_<name>.<i>.out (stdout) and
# .<i>.err (stderr); retries write job_<name>.<i>.a<k>.out/.err. job_<name>.log gets the last 15 lines.
# Keep this file ASCII: Windows PowerShell 5.1 reads a BOM-less .ps1 as ANSI.
param(
  [Parameter(Mandatory = $true)][string]$name,
  [Parameter(Mandatory = $true)][string]$stepstr,
  [string]$logdir = "",
  [string]$workdir = "",
  [string]$python = "",
  [int]$first = 1
)
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"  # so the per-step .out grows while the step runs (jobs.py watch uses it)
if (-not $logdir) { $logdir = Join-Path $env:TEMP "lead" }
if (-not $workdir) { $workdir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
if (-not $python) {
  $python = Join-Path $workdir ".venv\Scripts\python.exe"
  if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
}
if ($first -lt 1) { $first = 1 }
$null = New-Item -ItemType Directory -Force -Path $logdir
Set-Location -LiteralPath $workdir
$log = Join-Path $logdir "job_$name.log"
"START $(Get-Date -Format s)" | Out-File -Encoding utf8 -LiteralPath $log
# metadata for tools/runners/jobs.py (status / resume after a reboot)
"STEPS $stepstr", "PID $PID", "KIND seq", "FIRST $first" | Out-File -Append -Encoding utf8 -LiteralPath $log
$steps = $stepstr -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ }
$idx = $first - 1
$retrybase = 60
if ($env:JOBS_RETRY_BASE -match '^\d+$') { $retrybase = [int]$env:JOBS_RETRY_BASE }  # tests only
foreach ($s in $steps) {
  $idx++
  # modifiers: "?" (soft) and "retry<N>:" in any order
  $soft = $false
  $retries = 0
  $cmdline = $s
  while ($true) {
    if ($cmdline -match '^\?\s*(.*)$') { $soft = $true; $cmdline = $Matches[1] }
    elseif ($cmdline -match '^retry(\d+):\s*(.*)$') { $retries = [int]$Matches[1]; $cmdline = $Matches[2] }
    else { break }
  }
  "== $s  $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
  $attempt = 0
  $code = 1
  while ($true) {
    $attempt++
    $suffix = if ($attempt -gt 1) { ".a$attempt" } else { "" }
    $outf = Join-Path $logdir "job_$name.$idx$suffix.out"
    $errf = Join-Path $logdir "job_$name.$idx$suffix.err"
    $code = 1
    try {
      $p = Start-Process -FilePath $python -ArgumentList $cmdline -NoNewWindow -PassThru `
        -RedirectStandardOutput $outf -RedirectStandardError $errf -ErrorAction Stop
      $null = $p.Handle  # without this ExitCode is empty after WaitForExit
      $p.WaitForExit()
      $code = $p.ExitCode
      Get-Content -LiteralPath $outf, $errf -Encoding utf8 | Select-Object -Last 15 |
        Out-File -Append -Encoding utf8 -LiteralPath $log
    } catch {
      "could not start step: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 -LiteralPath $log
    }
    "exit $code" | Out-File -Append -Encoding utf8 -LiteralPath $log
    if ($code -eq 0 -or $attempt -gt $retries) { break }
    $wait = $retrybase * [math]::Pow(2, [math]::Min($attempt - 1, 2))
    "RETRY $attempt/$retries in ${wait}s $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
    Start-Sleep -Seconds $wait
  }
  if ($code -ne 0) {
    if ($soft) {
      "SOFTFAIL $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
      continue
    }
    "FAIL $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
    exit 1
  }
}
"DONE $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 -LiteralPath $log
exit 0
