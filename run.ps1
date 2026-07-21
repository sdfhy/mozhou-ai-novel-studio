param(
    [switch]$Lan
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv .venv
}

& .\.venv\Scripts\python.exe -c "import fastapi, httpx, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) {
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "First run: configure your model and API key on the Model & API page." -ForegroundColor Yellow
}

$bindAddress = if ($Lan) { "0.0.0.0" } else { "127.0.0.1" }

if ($Lan) {
    $privateAddress = [System.Net.Dns]::GetHostAddresses([System.Net.Dns]::GetHostName()) |
        Where-Object {
            $_.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork -and
            $_.IPAddressToString -match "^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[0-1])\.)"
        } |
        Select-Object -First 1 -ExpandProperty IPAddressToString

    Write-Host ""
    Write-Host "Phone/LAN mode is enabled." -ForegroundColor Green
    Write-Host "Keep the phone and this PC on the same trusted Wi-Fi."
    if ($privateAddress) {
        Write-Host "Open this address on the phone: http://${privateAddress}:8765" -ForegroundColor Cyan
    } else {
        Write-Host "No private LAN IPv4 address was found. Run ipconfig and use the PC's IPv4 address with port 8765." -ForegroundColor Yellow
    }
    Write-Host "Anyone on this LAN can access Mo Zhou while this window is open. Close it when finished." -ForegroundColor Yellow
    Write-Host ""
} else {
    Write-Host "Open on this PC: http://127.0.0.1:8765" -ForegroundColor Cyan
}

$env:PYTHONPATH = (Get-Location).Path
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host $bindAddress --port 8765
