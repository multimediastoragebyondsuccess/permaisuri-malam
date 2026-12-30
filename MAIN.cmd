@echo off
title Permaisuri Malam - biar tetingkap ini terbuka masa main
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js tak jumpa. Pasang dari https://nodejs.org dulu.
  pause
  exit /b 1
)
start "" http://localhost:8231/
node tools\serve.mjs 8231
if errorlevel 1 echo Pelayan mungkin dah berjalan. Buka http://localhost:8231/
pause
