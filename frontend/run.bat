@echo off
echo ========================================
echo   TestAgent - Frontend Startup
echo ========================================

cd /d "%~dp0"

:: Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [error] Node.js not found, please install Node.js 18+
    pause
    exit /b 1
)

:: Install dependencies
echo [1/2] Installing dependencies...
call npm install

:: Start dev server
echo [2/2] Starting frontend dev server (http://localhost:3000)...
echo ========================================
call npm run dev

pause
