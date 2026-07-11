@echo off
echo ========================================
echo   TestAgent - Backend Startup
echo ========================================

cd /d "%~dp0"

if not exist ".env" (
    echo [.env not found] copying from .env.example ...
    copy .env.example .env
    echo [tip] please edit .env to configure your API Key
)

echo Starting backend (http://localhost:8000)...
echo ========================================
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

pause
    