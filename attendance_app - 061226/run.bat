@echo off
title Woodlands Zone 6 Attendance App
color 0A

:: Always run from this script's own directory
cd /d "%~dp0"

echo ========================================================
echo   Woodlands Zone 6 Attendance App
echo ========================================================
echo.

:: [1/4] Clear stale Python and Streamlit caches
echo [1/4] Clearing caches...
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

:: Clear Streamlit internal disk cache (for @st.cache_data)
if exist "%USERPROFILE%\.streamlit\cache" (
    rd /s /q "%USERPROFILE%\.streamlit\cache"
    echo       Cleared Streamlit disk cache.
)
endlocal
echo.

:: [2/4] Verify Python is available
echo [2/4] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in your PATH.
    pause
    exit /b 1
)
python --version
echo.

:: [3/4] Start Streamlit
echo [3/4] Launching Streamlit locally on Port 8501...
echo       (Close this window or press Ctrl+C to stop the server)
echo.
python -m streamlit run app.py --server.port 8501

:: If Streamlit crashes, keep the window open so you can read the error
echo.
echo ========================================================
echo   App stopped. Press any key to close this window.
echo ========================================================
pause