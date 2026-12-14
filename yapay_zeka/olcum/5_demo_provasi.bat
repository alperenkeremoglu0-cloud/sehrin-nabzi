@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin.
  pause
  exit /b
)
echo Canli demo provasi basliyor (yaklasik 1 dakika)...
echo.
python -X utf8 demo_provasi.py
echo.
echo BITTI. Claude'a "bitti" yazabilirsiniz.
pause
