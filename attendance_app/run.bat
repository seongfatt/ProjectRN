@echo off
title Woodlands Zone 6 Attendance App
color 0A

:: Always run from this script's own directory — safe no matter where you double-click from
cd /d "%~dp0"

echo ========================================================
echo   Woodlands Zone 6 Attendance App
echo ========================================================
echo.

:: [1/4] Clear stale Python caches
echo [1/4] Clearing __pycache__ folders and .pyc files...
setlocal enabledelayedexpansion
set CLEARED=0
for /d /r "%~dp0" %%d in (__pycache__) do (
    if exist "%%d" (
        rd /s /q "%%d"
        set /a CLEARED+=1
    )
)
del /s /q "%~dp0*.pyc"    >nul 2>&1
del /s /q "%~dp0*.pyo"    >nul 2>&1
echo       Cleared !CLEARED! __pycache__ folder(s).
endlocal
echo.

:: [2/4] Verify Python is available
echo [2/4] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in your PATH.
    echo Install Python 3.11.9 from python.org and try again.
    pause
    exit /b 1
)
python --version
echo.

:: [3/4] (Optional) Install missing requirements
:: Uncomment the next line if you want automatic dependency check:
:: pip install -r requirements.txt --quiet

:: [4/4] Start Streamlit
echo [3/4] Launching Streamlit...
echo       (Close this window or press Ctrl+C to stop the server)
echo.
python -m streamlit run app.py

:: If Streamlit crashes, keep the window open so you can read the error
echo.
echo ========================================================
echo   App stopped. Press any key to close this window.
echo ========================================================
pause