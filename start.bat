@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo [Dota 2 迷乱奇境助手] 正在启动置顶悬浮窗模式（按 Ctrl+C 可关闭）...
python app.py
pause
