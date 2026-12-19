@echo off
chcp 65001 >nul
title Instalar Fotos repetidas
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 instalar.py) else (python instalar.py)
echo.
pause
