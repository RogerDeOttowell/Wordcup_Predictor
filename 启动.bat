@echo off
chcp 65001 >nul
title 2026 世界杯预测系统

echo.
echo  ============================================
echo   2026 世界杯冠军预测系统
echo  ============================================
echo.
echo  启动中...
echo.

cd /d "%~dp0backend"

:: 检查 Python 是否安装
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [错误] 未检测到 Python，请先安装 Python 3.10+
    echo  下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: 检查依赖是否安装
python -c "import fastapi" >nul 2>&1
if %errorlevel% neq 0 (
    echo  [提示] 首次运行，正在安装依赖...
    pip install -r requirements.txt -q
)

:: 延迟 2 秒后打开浏览器
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:8000"

echo  [OK] 服务已启动
echo  [OK] 浏览器访问: http://localhost:8000
echo.
echo  按 Ctrl+C 停止服务
echo.

python -m uvicorn main:app --host 127.0.0.1 --port 8000

echo.
echo  服务已停止
pause
