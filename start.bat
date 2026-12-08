@echo off
rem Opens the app in its own window. For a Desktop / Start Menu shortcut without this
rem console window, run install-windows.bat once.
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 scripts\app.py --window & exit /b)
where pythonw >nul 2>nul && (start "" pythonw scripts\app.py --window & exit /b)
where py >nul 2>nul && (py -3 scripts\app.py --window & exit /b)
where python >nul 2>nul && (python scripts\app.py --window & exit /b)
echo Python 3 bulunamadi / Python 3 not found.
echo https://www.python.org/downloads/ adresinden kurup tekrar deneyin.
pause
