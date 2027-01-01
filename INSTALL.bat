@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Local app setup

rem Guided Windows setup for this demo. Double-click this file.
rem It needs no administrator rights, changes no Windows settings and asks
rem for no passwords. See install_app.py for the details.

call :findpy
if defined PYCMD goto :run
call :needpy
if not defined PYCMD goto :giveup

:run
%PYCMD% "%~dp0install_app.py" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo Setup did not finish. Read the message above, fix it and run INSTALL.bat again.
  pause
)
exit /b %RC%

:findpy
set "PYCMD="
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 set "PYCMD=py -3"
if defined PYCMD goto :eof
python -c "import sys" >nul 2>nul
if not errorlevel 1 set "PYCMD=python"
if defined PYCMD goto :eof
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 set "PYCMD=python3"
goto :eof

:needpy
set "TRIES=0"
:askpy
if %TRIES% GEQ 3 goto :eof
set /a TRIES+=1
echo.
echo Python 3.12 or newer was not found on this PC.
echo 1. I will open the official download page: https://www.python.org/downloads/windows/
echo 2. Download and run the installer. Tick "Add python.exe to PATH".
echo 3. When it finishes, come back to this window and press any key.
if not defined APP_INSTALL_NO_BROWSER start "" "https://www.python.org/downloads/windows/"
pause >nul
call :findpy
if defined PYCMD goto :eof
goto :askpy

:giveup
echo.
echo If you just installed Python, close this window and open INSTALL.bat again
echo (a new window picks up the new PATH).
echo Otherwise install Python from https://www.python.org/downloads/ and run INSTALL.bat again.
pause
exit /b 1
