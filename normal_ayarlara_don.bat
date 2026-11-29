@echo off
chcp 65001 >nul
title Normal Laptop Güç Ayarlarına Dön
echo Laptop kapağı ve uyku ayarları standart haline döndürülüyor...
powercfg /change monitor-timeout-ac 10
powercfg /change monitor-timeout-dc 5
powercfg /change standby-timeout-ac 30
powercfg /change standby-timeout-dc 15
powercfg /setacvalueindex SCHEME_CURRENT 4f971e89-eebd-4455-a8de-9e59040e7347 5ca83367-6e45-459f-a27b-476b1d01c936 1
powercfg /setdcvalueindex SCHEME_CURRENT 4f971e89-eebd-4455-a8de-9e59040e7347 5ca83367-6e45-459f-a27b-476b1d01c936 1
powercfg /setactive SCHEME_CURRENT
echo [OK] Ayarlar normale döndü (Kapak kapatınca uyku modu aktif, ekran süresi 10 dk).
timeout /t 3 /nobreak >nul
