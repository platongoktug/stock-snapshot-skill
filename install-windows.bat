@echo off
rem Creates "Hisse Ozeti" shortcuts on the Desktop and in the Start Menu.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 scripts\install_shortcut.py %* & goto :done)
where python >nul 2>nul && (python scripts\install_shortcut.py %* & goto :done)
echo Python 3 bulunamadi / Python 3 not found. https://www.python.org/downloads/
:done
pause
