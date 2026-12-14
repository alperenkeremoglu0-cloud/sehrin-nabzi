@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin.
  pause
  exit /b
)
echo Metin testi basliyor (6-7 dakika surer, pencereyi kapatmayin)...
python -m pip install -q google-genai pillow --disable-pip-version-check
python -X utf8 metin_testi.py
echo.
echo BITTI. Claude'a "bitti" yazabilirsiniz.
pause
