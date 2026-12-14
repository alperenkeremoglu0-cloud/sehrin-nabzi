@echo off
chcp 65001 >nul
title Sehir Nabzi - demo sifreleri
cd /d "%~dp0"
echo.
echo  Birim, koordinasyon ve demo vatandas hesaplarinin sifreleri VARSAYILANA doner.
echo  Vatandaslarin kendi actigi hesaplara dokunulmaz. Uygulama acikken de calistirilabilir.
echo.
python -X utf8 yonetim.py sifreleri-sifirla
echo.
pause
