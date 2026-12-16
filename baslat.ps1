# Demo baslatma betigi: listener'i ve API'yi (uvicorn) ayri pencerelerde acar,
# sonra log ekranini tarayicida acar.
#
# Calistirma (proje kokunde):
#   powershell -ExecutionPolicy Bypass -File .\baslat.ps1
# SNMP poller'i da acmak icin:
#   powershell -ExecutionPolicy Bypass -File .\baslat.ps1 -Poller
#
# Not: Bu dosya bilerek sadece ASCII karakter iceriyor. Windows PowerShell 5.1,
# BOM'suz dosyalardaki Turkce karakterleri bozabiliyor.

param(
    [switch]$Poller
)

$kok = $PSScriptRoot
$python = Join-Path $kok "venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "venv bulunamadi: $python" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $kok ".env"))) {
    Write-Host ".env bulunamadi. .env.example'i kopyalayip sifreyi yaz." -ForegroundColor Red
    exit 1
}

# Her program kendi penceresinde calisir. -NoExit: program hata verip
# kapanirsa pencere acik kalir, hatayi okuyabiliriz.
function Start-Pencere($baslik, $komut) {
    $tam = "`$Host.UI.RawUI.WindowTitle = '$baslik'; Set-Location '$kok'; & '$python' $komut"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $tam
}

Start-Pencere "Syslog listener (UDP 5140)" "-m syslog.listener"
Start-Pencere "API (http://127.0.0.1:8000)" "-m uvicorn main:app --host 127.0.0.1 --port 8000"
if ($Poller) {
    Start-Pencere "SNMP poller" "-m snmp.poller"
}

# uvicorn'un acilmasi icin kisa bir bekleme, sonra tarayici.
Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:8000/logs.html"

Write-Host "Baslatildi. Durdurmak icin acilan pencerelerde Ctrl+C." -ForegroundColor Green
