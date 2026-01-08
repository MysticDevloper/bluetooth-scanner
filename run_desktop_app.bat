@echo off
REM Bluetooth Scanner Desktop Application Launcher
REM Runs the real Bluetooth scanner as a desktop application

echo Starting Real Bluetooth Scanner Desktop Application...
echo.

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8+ from https://python.org
    echo Then install Bluetooth libraries: pip install bleak
    pause
    exit /b 1
)

REM Check if bleak is installed
python -c "import bleak" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing Bluetooth libraries...
    pip install bleak
    if %errorlevel% neq 0 (
        echo ERROR: Failed to install bleak library
        echo Please run: pip install bleak
        pause
        exit /b 1
    )
)

echo Bluetooth libraries available.
echo Starting desktop application...
echo.

REM Run the desktop application
python bluetooth_scanner_app.py

echo.
echo Application closed.
pause