@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin.
  pause
  exit /b
)
echo Kanada (Calgary) elektrik testi basliyor (4-5 dakika surer)...
python -X utf8 kanada_testi.py
echo.
echo BITTI. Claude'a "bitti" yazabilirsiniz.
pause
