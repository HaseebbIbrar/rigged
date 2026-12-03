@echo off
cd /d "%~dp0"
echo ===== Checking Python =====
python --version
echo.
echo ===== Installing ursina =====
python -m pip install --upgrade pip
python -m pip install ursina
echo.
echo ===== Launching Rigged 3D =====
python main3d.py
echo.
echo ===== Done (exit code %ERRORLEVEL%) =====
pause
