@echo off
chcp 65001 >nul
title Upwork AI Radar & Video Otomasyonu - Durdur
cd /d "%~dp0"

echo ===================================================================
echo   Upwork AI Radar, Watchdog ^& Cloudflare Durduruluyor...
echo ===================================================================
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
  "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*watchdog.ps1*' -or $_.CommandLine -like '*src/server.js*' -or $_.CommandLine -like '*render_video_generator.py*' -or $_.Name -eq 'cloudflared.exe' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Write-Host '[OK] Tum servisler ve arka plan islemleri durduruldu.'"

echo.
timeout /t 3 /nobreak >nul
