@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%GEMINI_API_KEY%"=="" (
  echo GEMINI_API_KEY bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin.
  pause
  exit /b
)
echo Takimin 62 ornekli dogruluk testi, yapay zeka modulumuzle (8-10 dakika)...
cd ..\..
python -m pip install -q -r requirements.txt --disable-pip-version-check
python -X utf8 testler\dogruluk_testi.py --modul yapay_zeka\siniflandirici.py:siniflandir --bekle 6
echo.
echo Rapor: testler\test_raporu.md
echo.
echo BITTI. Claude'a "bitti" yazabilirsiniz.
pause
