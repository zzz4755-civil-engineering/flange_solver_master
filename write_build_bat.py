# -*- coding: utf-8 -*-
"""Write build_exe.bat with ASCII + CRLF, no BOM."""
import os
bat = r"""@echo off
setlocal
echo ========================================
echo   Build EXE - Flange Master
echo ========================================
echo.

cd /d "%~dp0"

if not exist "flange_design_gui.py" (
    echo [ERROR] flange_design_gui.py not found.
    goto :err
)

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python and add to PATH.
    goto :err
)

if exist "requirements.txt" (
    echo [1/5] Installing dependencies...
    pip install -r requirements.txt -q
    if errorlevel 1 (
        echo [WARN] Some dependencies failed; continuing build.
    )
    echo.
)

echo [2/5] Checking PyInstaller...
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] PyInstaller install failed.
        goto :err
    )
)
echo.

echo [3/5] Building main program...
pyinstaller --noconfirm flange_design.spec
if errorlevel 1 (
    echo [ERROR] Main program build failed.
    goto :err
)
echo.

echo [4/5] Building launcher...
pyinstaller --noconfirm launcher.spec
if errorlevel 1 (
    echo [ERROR] Launcher build failed.
    goto :err
)
echo.

echo [5/5] Copying exe to launcher folder...
if not exist "dist\launcher" mkdir "dist\launcher"
set MAIN_EXE=法兰盘大师.exe
if exist "dist\%MAIN_EXE%" (
    copy /Y "dist\%MAIN_EXE%" "dist\launcher\" >nul
    echo   Copied to dist\launcher\
) else (
    echo [WARN] dist\%MAIN_EXE% not found.
)
echo.

echo ========================================
echo   Build finished
echo ========================================
echo   Run: dist\launcher\launcher.exe
echo   Or:  dist\%MAIN_EXE%
echo.
goto :end

:err
echo Build failed. Check errors above.

:end
pause
"""
root = os.path.dirname(os.path.abspath(__file__))
path = os.path.join(root, "build_exe.bat")
with open(path, "wb") as f:
    f.write(bat.replace("\n", "\r\n").encode("gbk"))
print("Written:", path)
