@echo off
setlocal
title Student Management System
cd /d "%~dp0"

echo ============================================
echo   Student Management System
echo ============================================
echo.

REM ---- 1. Check that Python is installed ----
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
    where py >nul 2>nul && set "PY=py"
)
if not defined PY (
    echo [ERROR] Python was not found on this computer.
    echo.
    echo Please install Python 3 from https://www.python.org/downloads/
    echo IMPORTANT: tick "Add Python to PATH" during installation,
    echo then double-click run.bat again.
    echo.
    pause
    exit /b 1
)
echo [OK] Python found.

REM ---- 2. Create the virtual environment if needed ----
if not exist "venv\Scripts\activate.bat" (
    echo Creating virtual environment...
    %PY% -m venv venv
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        pause
        exit /b 1
    )
)

REM ---- 3. Activate it ----
call "venv\Scripts\activate.bat"

REM ---- 4. Install dependencies ----
echo Installing dependencies...
python -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Could not install dependencies. Check your internet connection.
    pause
    exit /b 1
)

REM ---- 5 & 6. Open the browser shortly, then start Flask ----
echo.
echo Starting the app at http://127.0.0.1:5000
echo Keep this window open while using the app. Close it to stop the server.
echo.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:5000"
python app.py

echo.
echo The server has stopped.
pause
