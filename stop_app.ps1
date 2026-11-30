<#
.SYNOPSIS
    Safely stops only the FastAPI and React/Vite processes started by run_app.ps1.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "SilentlyContinue"

$ProjectRoot = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
$PidFile = Join-Path $ProjectRoot ".run_app_pids.json"

function Stop-ProcessTree {
    param([int]$ProcessId, [string]$Label)
    if ($ProcessId -le 0) { return }
    $p = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if ($p) {
        & cmd.exe /c "taskkill /PID $ProcessId /T /F >nul 2>&1" | Out-Null
        Write-Host "Stopped $Label (PID $ProcessId)." -ForegroundColor Green
    } else {
        Write-Host "$Label (PID $ProcessId) is not running." -ForegroundColor DarkGray
    }
}

if (-not (Test-Path $PidFile)) {
    Write-Host "No active launcher PID file found (.run_app_pids.json). Nothing to stop." -ForegroundColor Yellow
    exit 0
}

try {
    $data = Get-Content $PidFile -Raw | ConvertFrom-Json
    if ($data.frontend_pid) { Stop-ProcessTree -ProcessId ([int]$data.frontend_pid) -Label "React/Vite frontend" }
    if ($data.backend_pid) { Stop-ProcessTree -ProcessId ([int]$data.backend_pid) -Label "FastAPI backend" }
} finally {
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}
