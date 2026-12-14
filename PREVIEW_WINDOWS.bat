@echo off
title VPSComparison V2.8 Preview
cd /d "%~dp0"
if not exist "%~dp0www\index.html" (
  echo ERROR: www/index.html is missing. Extract the full ZIP first.
  pause
  exit /b 1
)
echo Preview: http://127.0.0.1:8004/
echo Compare: http://127.0.0.1:8004/pricing/
echo Benchmarks: http://127.0.0.1:8004/benchmarks/
echo Black Friday: http://127.0.0.1:8004/black-friday/
where py >nul 2>nul
if errorlevel 1 (
  python -m http.server 8004 --bind 127.0.0.1 --directory "%~dp0www"
) else (
  py -3 -m http.server 8004 --bind 127.0.0.1 --directory "%~dp0www"
)
pause
