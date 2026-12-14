@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -q google-genai pillow --disable-pip-version-check
python -X utf8 kontrol.py
echo.
pause
