@echo off
chcp 65001 >nul
title 2026 世界杯预测系统
color 0A

echo.
echo  ================================================
echo    2026 世界杯冠军预测系统
echo    World Cup 2026 Champion Predictor
echo  ================================================
echo.

cd /d "%~dp0backend"

:: ── 1. 检查 Python ──
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo  [错误] 未检测到 Python，请先安装 Python 3.10+
    echo  下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  [OK] Python %PYVER%

:: ── 2. 安装依赖 ──
python -c "import fastapi" >nul 2>&1
if %errorlevel% neq 0 (
    echo  [提示] 首次运行，正在安装依赖...
    pip install -r requirements.txt -q
    if %errorlevel% neq 0 (
        color 0C
        echo  [错误] 依赖安装失败
        pause
        exit /b 1
    )
)
echo  [OK] 依赖已就绪

:: ── 3. 检查前端静态文件 ──
if not exist "static\index.html" (
    echo  [提示] 未检测到前端文件，正在构建...
    cd /d "%~dp0frontend"
    call npm run build
    cd /d "%~dp0backend"
    if not exist "static\index.html" (
        echo  [警告] 前端构建失败，将以纯 API 模式运行
    )
)
if exist "static\index.html" (
    echo  [OK] 前端页面已就绪
) else (
    echo  [提示] 仅 API 模式，请访问 http://localhost:8000/docs
)

:: ── 4. 检查 .env 配置 ──
if exist ".env" (
    findstr /c:"QWEN_API_KEY=sk-" .env >nul 2>&1
    if %errorlevel% equ 0 (
        echo  [OK] Qwen AI 对话已配置
    ) else (
        echo  [提示] Qwen API Key 未配置，AI 对话功能不可用
        echo         编辑 backend\.env 添加 QWEN_API_KEY 以启用
    )
    findstr /c:"API_KEY=" .env >nul 2>&1
    if %errorlevel% equ 0 (
        echo  [OK] 管理员 API Key 已配置
    )
) else (
    echo  [提示] 未找到 .env 配置文件
)

echo.
echo  ================================================
echo   服务启动中...
echo  ================================================
echo.

:: ── 5. 延迟打开浏览器 ──
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:8000"

echo  [OK] 服务已启动
echo.
echo   访问地址:
echo     前端页面:  http://localhost:8000
echo     API 文档:  http://localhost:8000/docs
echo.
echo   功能导航:
echo     /dashboard  总览仪表盘
echo     /prediction 冠军预测 (蒙特卡洛模拟)
echo     /bracket    赛程对阵图
echo     /match      比分预测
echo     /chat       AI 世界杯分析师 (需配置 Qwen)
echo     /analysis   球队分析对比
echo     /data       数据采集管理
echo.
echo  按 Ctrl+C 停止服务
echo.

python -m uvicorn main:app --host 127.0.0.1 --port 8000

echo.
echo  服务已停止
pause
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
