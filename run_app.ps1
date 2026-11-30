<#
.SYNOPSIS
    One-command launcher for the Multi-Agent AI Research Assistant (FastAPI + React/Vite).
.EXAMPLE
    .\run_app.ps1
    .\run_app.ps1 -Detached
    .\run_app.ps1 -NoBrowser
#>
[CmdletBinding()]
param(
    [switch]$Detached,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$ProjectRoot = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$WebDir = Join-Path $ProjectRoot "web"
$NodeModules = Join-Path $WebDir "node_modules"
$PidFile = Join-Path $ProjectRoot ".run_app_pids.json"
$LogDir = Join-Path $ProjectRoot ".logs"

$BackendHost = "127.0.0.1"
$BackendPort = 8000
$FrontendPort = 5173
$BackendUrl = "http://${BackendHost}:${BackendPort}"
$FrontendUrl = "http://localhost:${FrontendPort}"

function Test-PortListening {
    param([int]$Port)
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        return ($null -ne $conn)
    } catch {
        return $false
    }
}

function Stop-ProcessTree {
    param([int]$ProcessId)
    if ($ProcessId -le 0) { return }
    try {
        $p = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
        if ($p) {
            & cmd.exe /c "taskkill /PID $ProcessId /T /F >nul 2>&1" | Out-Null
        }
    } catch {
        # Ignore already-exited processes
    }
}

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Magenta
Write-Host "  Multi-Agent AI Research Assistant (React + FastAPI)" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Magenta
Write-Host "Project root: $ProjectRoot" -ForegroundColor DarkGray

# 1. Verify .venv & Python dependencies (without reinstalling)
if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Virtual environment not found at: $VenvPython" -ForegroundColor Red
    Write-Host "        Create it and install dependencies first: python -m venv .venv && .\.venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

& $VenvPython -c "import fastapi, uvicorn, langgraph" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Required Python packages (fastapi, uvicorn, langgraph) are missing in .venv." -ForegroundColor Red
    Write-Host "        Install them with: .\.venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

# 2. Verify Node.js, npm, and web/node_modules (without reinstalling or rebuilding)
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$NpmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NodeCmd -or -not $NpmCmd) {
    Write-Host "[ERROR] Node.js and npm are required to run the React frontend." -ForegroundColor Red
    Write-Host "        Install Node.js LTS from https://nodejs.org/" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path $NodeModules)) {
    Write-Host "[ERROR] Frontend dependencies not found at: $NodeModules" -ForegroundColor Red
    Write-Host "        Run once: cd web; npm install" -ForegroundColor Yellow
    exit 1
}

# 3. Prevent duplicate launches
if ((Test-PortListening -Port $BackendPort) -or (Test-PortListening -Port $FrontendPort)) {
    Write-Host "[WARN] Port $BackendPort or $FrontendPort is already in use." -ForegroundColor Yellow
    Write-Host "       If an earlier launcher session is running, run .\stop_app.ps1 first." -ForegroundColor Yellow
    if (-not $NoBrowser -and (Test-PortListening -Port $FrontendPort)) {
        Start-Process $FrontendUrl | Out-Null
    }
    exit 0
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$BackendOut = Join-Path $LogDir "backend.out.log"
$BackendErr = Join-Path $LogDir "backend.err.log"
$FrontendOut = Join-Path $LogDir "frontend.out.log"
$FrontendErr = Join-Path $LogDir "frontend.err.log"

$BackendProc = $null
$FrontendProc = $null
$StartedPids = @()

try {
    Write-Host "[1/2] Starting FastAPI backend on $BackendUrl ..." -ForegroundColor Cyan
    $BackendProc = Start-Process `
        -FilePath $VenvPython `
        -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", $BackendHost, "--port", "$BackendPort" `
        -WorkingDirectory $ProjectRoot `
        -RedirectStandardOutput $BackendOut `
        -RedirectStandardError $BackendErr `
        -WindowStyle Hidden `
        -PassThru
    $StartedPids += $BackendProc.Id

    # Wait for FastAPI /api/ready (max 60s)
    $BackendReady = $false
    for ($i = 0; $i -lt 60; $i++) {
        if ($BackendProc.HasExited) {
            Write-Host "[ERROR] FastAPI backend exited unexpectedly." -ForegroundColor Red
            if (Test-Path $BackendErr) { Get-Content $BackendErr -Tail 25 }
            exit 1
        }
        try {
            $resp = Invoke-WebRequest -Uri "$BackendUrl/api/ready" -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -eq 200) {
                $BackendReady = $true
                break
            }
        } catch {
            # Still booting
        }
        Start-Sleep -Seconds 1
    }

    if (-not $BackendReady) {
        Write-Host "[ERROR] FastAPI backend did not become ready within 60 seconds." -ForegroundColor Red
        if (Test-Path $BackendErr) { Get-Content $BackendErr -Tail 25 }
        exit 1
    }
    Write-Host "      FastAPI ready at $BackendUrl" -ForegroundColor Green

    Write-Host "[2/2] Starting React + Vite dev server on $FrontendUrl ..." -ForegroundColor Cyan
    $FrontendProc = Start-Process `
        -FilePath $NpmCmd.Source `
        -ArgumentList "run", "dev" `
        -WorkingDirectory $WebDir `
        -RedirectStandardOutput $FrontendOut `
        -RedirectStandardError $FrontendErr `
        -WindowStyle Hidden `
        -PassThru
    $StartedPids += $FrontendProc.Id

    # Wait for Vite dev server (max 45s)
    $FrontendReady = $false
    for ($i = 0; $i -lt 45; $i++) {
        if ($FrontendProc.HasExited) {
            Write-Host "[ERROR] Vite dev server exited unexpectedly." -ForegroundColor Red
            if (Test-Path $FrontendErr) { Get-Content $FrontendErr -Tail 25 }
            exit 1
        }
        try {
            $resp = Invoke-WebRequest -Uri $FrontendUrl -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -eq 200) {
                $FrontendReady = $true
                break
            }
        } catch {
            # Still booting
        }
        Start-Sleep -Seconds 1
    }

    if (-not $FrontendReady) {
        Write-Host "[ERROR] React/Vite dev server did not become ready within 45 seconds." -ForegroundColor Red
        if (Test-Path $FrontendErr) { Get-Content $FrontendErr -Tail 25 }
        exit 1
    }

    # Persist ONLY the PIDs we started for safe shutdown via stop_app.ps1
    @{
        backend_pid = $BackendProc.Id
        frontend_pid = $FrontendProc.Id
        backend_url = $BackendUrl
        frontend_url = $FrontendUrl
        started_at = (Get-Date).ToString("o")
    } | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

    Write-Host ""
    Write-Host "All services are running!" -ForegroundColor Green
    Write-Host "  Frontend (React + Vite): $FrontendUrl" -ForegroundColor White
    Write-Host "  Backend  (FastAPI):      $BackendUrl  (Docs: $BackendUrl/docs)" -ForegroundColor White
    Write-Host "  Logs:                    $LogDir" -ForegroundColor DarkGray
    Write-Host ""

    if (-not $NoBrowser) {
        Start-Process $FrontendUrl | Out-Null
    }

    if ($Detached) {
        Write-Host "Running in detached mode. Stop safely anytime with: .\stop_app.ps1" -ForegroundColor Yellow
        exit 0
    }

    Write-Host "Press Ctrl+C to stop both services safely (or run .\stop_app.ps1 from another terminal)." -ForegroundColor Yellow
    while (-not $BackendProc.HasExited -and -not $FrontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
} finally {
    if (-not $Detached) {
        Write-Host ""
        Write-Host "Stopping launcher-managed services..." -ForegroundColor Yellow
        if ($FrontendProc) { Stop-ProcessTree -ProcessId $FrontendProc.Id }
        if ($BackendProc) { Stop-ProcessTree -ProcessId $BackendProc.Id }
        if (Test-Path $PidFile) { Remove-Item $PidFile -Force -ErrorAction SilentlyContinue }
        Write-Host "Stopped cleanly." -ForegroundColor Green
    }
}
