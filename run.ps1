$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "正在创建 Python 虚拟环境..."
    python -m venv .venv
}

& .\.venv\Scripts\python.exe -c "import fastapi, httpx, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) {
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "首次运行：服务启动后可直接在网页的“模型与 API”页面完成配置。" -ForegroundColor Yellow
}

$env:PYTHONPATH = (Get-Location).Path
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
