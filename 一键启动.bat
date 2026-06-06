@echo off
chcp 65001 >nul
setlocal

echo =========================================
echo             FundLens Start
echo =========================================
echo.

REM 获取脚本所在目录作为项目根目录
set "PROJECT_ROOT=%~dp0"
set "VENV_PATH=%PROJECT_ROOT%.venv"
set "BACKEND_PATH=%PROJECT_ROOT%Backend"
set "FRONTEND_PATH=%PROJECT_ROOT%Frontend"

REM 检查 Python
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.9+ and add to PATH.
    pause
    exit /b 1
)

REM 检查 Node.js
where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Node.js not found. Please install Node.js LTS and add to PATH.
    pause
    exit /b 1
)

REM 检查虚拟环境
if not exist "%VENV_PATH%\Scripts\python.exe" (
    echo [INFO] Creating virtual environment...
    python -m venv "%VENV_PATH%"
    echo [OK] Virtual environment created.
)

REM 检查后端依赖
echo [INFO] Downloading dependencies (15 packages)...
call "%VENV_PATH%\Scripts\pip.exe" install -r "%BACKEND_PATH%\requirements.txt" -q --disable-pip-version-check --no-input
if %errorlevel% neq 0 (
    echo [ERROR] Package install failed.
    pause
    exit /b 1
)
echo [OK] Done.

REM 检查 .env 文件
if not exist "%BACKEND_PATH%\.env" (
    echo [WARN] .env file not found, copying from .env.example...
    copy "%BACKEND_PATH%\.env.example" "%BACKEND_PATH%\.env" >nul
    echo [WARN] Please edit Backend\.env and fill in your LLM API Key!
)

REM 检查前端依赖
if not exist "%FRONTEND_PATH%\node_modules" (
    echo [INFO] Installing frontend dependencies...
    cd /d "%FRONTEND_PATH%"
    call npm install
)

REM 启动后端（新窗口）
echo.
echo [INFO] Starting backend...
start "FundLens Backend" cmd /k "cd /d %BACKEND_PATH% && %VENV_PATH%\Scripts\python.exe app.py"

REM 给后端一点启动时间
timeout /t 2 /nobreak >nul

REM 启动前端（新窗口）
echo [INFO] Starting frontend...
start "FundLens Frontend" cmd /k "cd /d %FRONTEND_PATH% && npm run dev"

echo.
echo =========================================
echo [OK] FundLens started!
echo     Backend : http://127.0.0.1:5000
echo     Frontend: http://127.0.0.1:5173
echo =========================================
echo.
echo Press any key to close this window (services keep running in their own windows).
pause
