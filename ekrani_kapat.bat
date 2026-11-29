@echo off
title Ekrani Kapat (Bot Arka Planda Calismaya Devam Eder)
echo Ekran 1 saniye icinde tamamen kapanacak (fareyi oynatinca geri acilir)...
timeout /t 1 /nobreak >nul
powershell.exe -NoProfile -NonInteractive -Command "Add-Type -TypeDefinition ('using System.Runtime.InteropServices;public class S{[DllImport('+([char]34)+'user32.dll'+([char]34)+')]public static extern int SendMessage(int h,int m,int w,int l);}');[S]::SendMessage(-1,0x0112,0xF170,2) | Out-Null"
