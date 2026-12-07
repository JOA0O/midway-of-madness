@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [迷乱奇境助手] 正在打包单文件可执行程序 dist\MidwayOfMadness.exe ...
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
python -m PyInstaller --noconfirm --clean --workpath "E:\antigravity\_tmp\pyinstaller_midway" --distpath "%~dp0dist" "%~dp0MidwayOfMadness.spec"
if errorlevel 1 (
    echo [错误] 打包失败，请检查上方日志。
    pause
    exit /b 1
)
echo.
echo [完成] 已生成: %~dp0dist\MidwayOfMadness.exe
pause
