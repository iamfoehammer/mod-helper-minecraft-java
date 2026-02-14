@echo off
echo ============================================
echo  Minecraft Mod Pack Merger - Build Script
echo ============================================
echo.

:: Check for Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH.
    echo Install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)

:: Install PyInstaller if missing
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo ERROR: Failed to install PyInstaller.
        pause
        exit /b 1
    )
)

echo.
echo Building executable...
echo.

python -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "MinecraftModPackMerger" ^
    --clean ^
    mod_pack_merger.py

if errorlevel 1 (
    echo.
    echo ERROR: Build failed.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  Build complete!
echo  Executable: dist\MinecraftModPackMerger.exe
echo ============================================
echo.
pause
