@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin.
  pause
  exit /b
)
echo Kutuphaneler kuruluyor...
python -m pip install -q google-genai pillow datasets --disable-pip-version-check
echo Fotograflar indiriliyor...
python -X utf8 foto_indir.py
echo.
echo Fotograf testi basliyor (8-10 dakika surer, pencereyi kapatmayin)...
python -X utf8 foto_testi.py
echo.
echo BITTI. Claude'a "bitti" yazabilirsiniz.
pause
