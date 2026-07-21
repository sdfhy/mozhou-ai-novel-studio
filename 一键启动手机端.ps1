$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

try {
    & "$PSScriptRoot\run.ps1" -Lan
} catch {
    Write-Host ""
    Write-Host "Mo Zhou failed to start:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ""
    Read-Host "Press Enter to close"
    exit 1
}
