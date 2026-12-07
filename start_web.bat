@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo [Dota 2 迷乱奇境助手] 正在启动副屏浏览器模式...
python app.py --web-only
pause
