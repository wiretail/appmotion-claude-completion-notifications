@echo off
echo ======================================
echo   AppMotion Setup
echo ======================================
echo.
echo Installing Python dependencies...
pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo.
    echo ERROR: pip install failed. Make sure Python is on your PATH.
    pause
    exit /b 1
)
echo.
echo Setup complete!
echo   Run:  python main.py   (with console, for first run)
echo   Or:   run.bat           (silent, tray-only)
pause
