<#
.SYNOPSIS
    STELLIX: FastAPI (8000) ve React/Vite (5173) sunucularini tek komutla baslatir.

.DESCRIPTION
    - Portlari ve calisan sunuculari kontrol eder (cift surec baslatmaz).
    - API saglik kontrolu gecmeden frontend'i baslatmaz.
    - Frontend, /api proxy'si de calisana kadar beklenir (502 onlenir).
    - Hazir olunca tarayiciyi acar. Ctrl+C ile yalnizca bu betigin baslattigi surecler kapatilir.

.PARAMETER NoBrowser
    Tarayiciyi acma.

.PARAMETER Prod
    Vite yerine uretim derlemesini (web/dist) yalnizca API uzerinden 8000 portunda sun.

.EXAMPLE
    .\start.ps1
    .\start.ps1 -Prod -NoBrowser
#>
[CmdletBinding()]
param(
    [switch]$NoBrowser,
    [switch]$Prod,
    [int]$ApiPort = 8000,
    [int]$WebPort = 5173
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$web = Join-Path $root 'web'
$python = Join-Path $root '.venv\Scripts\python.exe'
$logDir = Join-Path $root '.run'
$started = @()
$env:STELLIX_API_PORT = $ApiPort   # Vite proxy hedefi

function Test-PortOpen([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Test-Url([string]$Url) {
    try { return (Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 }
    catch { return $false }
}

function Wait-Until([scriptblock]$Condition, [int]$TimeoutSec, [string]$What, $Process) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (& $Condition) { return }
        if ($Process -and $Process.HasExited) { throw "$What baslatilamadi (surec kapandi). Gunluk: $logDir" }
        Start-Sleep -Milliseconds 500
    }
    throw "$What $TimeoutSec sn icinde hazir olmadi. Gunluk: $logDir"
}

function Stop-Tree($Process) {
    if ($Process -and -not $Process.HasExited) { & taskkill /PID $Process.Id /T /F | Out-Null }
}

if (-not (Test-Path $python)) {
    throw "Sanal ortam bulunamadi ($python). Once kurulum adimlarini uygulayin: README.md > Kurulum."
}
New-Item -ItemType Directory -Force $logDir | Out-Null

try {
    # ---- API ----
    $apiUrl = "http://localhost:$ApiPort/api/health"
    if (Test-PortOpen $ApiPort) {
        if (Test-Url $apiUrl) { Write-Host "[API] $ApiPort portunda STELLIX API zaten calisiyor; yeniden kullaniliyor." -ForegroundColor Yellow }
        else { throw "$ApiPort portu baska bir uygulama tarafindan kullaniliyor. Kapatin veya -ApiPort ile baska port secin." }
    } else {
        Write-Host "[API] Baslatiliyor (port $ApiPort)..." -ForegroundColor Cyan
        $api = Start-Process -FilePath $python -WorkingDirectory $root -WindowStyle Hidden -PassThru `
            -ArgumentList '-m', 'uvicorn', 'stellix.api.main:app', '--port', $ApiPort `
            -RedirectStandardOutput (Join-Path $logDir 'api.out.log') -RedirectStandardError (Join-Path $logDir 'api.err.log')
        $started += $api
        Wait-Until { Test-Url $apiUrl } 60 'API' $api
    }
    Write-Host "[API] Hazir: $apiUrl" -ForegroundColor Green

    # ---- Frontend ----
    if ($Prod) {
        if (-not (Test-Path (Join-Path $web 'dist\index.html'))) {
            Write-Host '[WEB] web/dist yok; uretim derlemesi yapiliyor...' -ForegroundColor Cyan
            Push-Location $web; try { npm install; npm run build } finally { Pop-Location }
            Write-Host '[WEB] Derleme tamamlandi. API yeniden baslatiliyor.' -ForegroundColor Yellow
            if ($started.Count -gt 0) { Stop-Tree $started[0]; $started = @() }
            $api = Start-Process -FilePath $python -WorkingDirectory $root -WindowStyle Hidden -PassThru `
                -ArgumentList '-m', 'uvicorn', 'stellix.api.main:app', '--port', $ApiPort `
                -RedirectStandardOutput (Join-Path $logDir 'api.out.log') -RedirectStandardError (Join-Path $logDir 'api.err.log')
            $started += $api
            Wait-Until { Test-Url $apiUrl } 60 'API' $api
        }
        $appUrl = "http://localhost:$ApiPort/"
    } else {
        $appUrl = "http://localhost:$WebPort/"
        if (Test-PortOpen $WebPort) {
            if (Test-Url "$appUrl") { Write-Host "[WEB] $WebPort portunda arayuz zaten calisiyor; yeniden kullaniliyor." -ForegroundColor Yellow }
            else { throw "$WebPort portu baska bir uygulama tarafindan kullaniliyor. Kapatin veya -WebPort ile baska port secin." }
        } else {
            if (-not (Test-Path (Join-Path $web 'node_modules'))) {
                Write-Host '[WEB] node_modules yok; npm install calistiriliyor...' -ForegroundColor Cyan
                Push-Location $web; try { npm install } finally { Pop-Location }
            }
            Write-Host "[WEB] Vite baslatiliyor (port $WebPort)..." -ForegroundColor Cyan
            $vite = Start-Process -FilePath 'cmd.exe' -WorkingDirectory $web -WindowStyle Hidden -PassThru `
                -ArgumentList '/c', "set CI=true&& npm run dev -- --port $WebPort --strictPort" `
                -RedirectStandardOutput (Join-Path $logDir 'web.out.log') -RedirectStandardError (Join-Path $logDir 'web.err.log')
            $started += $vite
            # Sayfa VE /api proxy'si cevap verene kadar bekle (502 onleme).
            Wait-Until { (Test-Url $appUrl) -and (Test-Url "http://localhost:$WebPort/api/health") } 90 'Arayuz' $vite
        }
    }
    Write-Host "[HAZIR] $appUrl" -ForegroundColor Green
    if (-not $NoBrowser) { Start-Process $appUrl }

    if ($started.Count -eq 0) { Write-Host 'Yeni surec baslatilmadi; cikiliyor.'; return }
    Write-Host 'Kapatmak icin Ctrl+C. (Yalnizca bu betigin baslattigi surecler kapatilir.)'
    while ($true) {
        Start-Sleep -Seconds 2
        foreach ($p in $started) { if ($p.HasExited) { throw "Bir sunucu beklenmedik sekilde kapandi (PID $($p.Id)). Gunluk: $logDir" } }
    }
} finally {
    foreach ($p in $started) { Stop-Tree $p }
    if ($started.Count -gt 0) { Write-Host 'Sunucular kapatildi.' -ForegroundColor Yellow }
}
