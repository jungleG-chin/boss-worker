@echo off
REM ================================================================
REM  启动本机 Ollama（本地免费模型服务）
REM  模型目录固定在 E 盘，程序在 E:\software\Ollama，不占 C 盘
REM  端口 11434，OpenAI 兼容端点 http://127.0.0.1:11434/v1
REM ================================================================
setlocal

set "OLLAMA_DIR=E:\software\Ollama"
set "OLLAMA_MODELS=E:\models\本地\ollama"
set "OLLAMA_HOST=127.0.0.1:11434"

if not exist "%OLLAMA_DIR%\ollama.exe" (
    echo [错误] 未找到 %OLLAMA_DIR%\ollama.exe
    echo 请先解压 ollama-windows-amd64.zip 到该目录。
    pause
    exit /b 1
)

REM 若服务已在跑，直接提示后退出，避免重复启动
curl -s --max-time 3 http://127.0.0.1:11434/api/version >nul 2>&1
if %errorlevel%==0 (
    echo [提示] Ollama 已在运行。
    curl -s http://127.0.0.1:11434/api/version
    echo.
    pause
    exit /b 0
)

echo ========================================================
echo   启动本地模型服务 (Ollama)
echo   程序目录: %OLLAMA_DIR%
echo   模型目录: %OLLAMA_MODELS%
echo   端点    : http://127.0.0.1:11434/v1
echo   已装模型:
"%OLLAMA_DIR%\ollama.exe" list
echo ========================================================
echo 按 Ctrl+C 停止服务
echo.

cd /d "%OLLAMA_DIR%"
"%OLLAMA_DIR%\ollama.exe" serve

endlocal
