@echo off
chcp 65001 >nul
title Sehir Nabzi - ORTAK SUNUCU
cd /d "%~dp0"
echo.
echo  Sehir Nabzi ORTAK SUNUCU olarak baslatiliyor: ayni Wi-Fi'daki diger cihazlar da baglanabilir...
echo  Gerekli paketler kontrol ediliyor (ilk seferde 1-3 dakika surebilir)
echo.
python -m pip install -r requirements.txt --disable-pip-version-check -q
if not errorlevel 1 goto paketler_tamam
echo  Tum paketler kurulamadi, temel paketler deneniyor...
python -m pip install fastapi uvicorn python-multipart pillow --disable-pip-version-check -q
if errorlevel 1 (
  echo.
  echo  Paket kurulumu basarisiz oldu. Bu pencerenin ekran goruntusunu alin.
  pause
  exit /b
)
:paketler_tamam
python -c "import firebase_admin" 2>nul || python -m pip install firebase-admin --disable-pip-version-check -q 2>nul || echo  (Istege bagli) Firestore kutuphanesi kurulamadi; uygulama yerel veritabaniyla calisir.
python -c "import cv2; cv2.CascadeClassifier" 2>nul || python -m pip install "opencv-python-headless>=4.8,<5" --disable-pip-version-check -q 2>nul || echo  (Istege bagli) Yuz bulaniklastirma modulu kurulamadi, uygulama onsuz calisir.
python -X utf8 calistir.py --ag
pause
