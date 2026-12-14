@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin.
  pause
  exit /b
)
echo Guvenlik testi basliyor (yaklasik 2 dakika)...
python -X utf8 guvenlik_testi.py
echo.
echo BITTI. Claude'a "bitti" yazabilirsiniz.
pause
