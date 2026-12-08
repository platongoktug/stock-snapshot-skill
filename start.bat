@echo off
title Stock Snapshot
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
where py >nul 2>nul && ((py -3 scripts\app.py %* || pause) & goto :eof)
where python >nul 2>nul && ((python scripts\app.py %* || pause) & goto :eof)
echo Python 3 bulunamadi / Python 3 not found.
echo https://www.python.org/downloads/ adresinden kurup tekrar deneyin.
pause
