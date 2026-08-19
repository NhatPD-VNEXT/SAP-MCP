@echo off
rem ============================================================
rem  SAP-MCP - cai dat moi truong chay
rem
rem  Chay mot lan sau khi clone:
rem      install.bat
rem
rem  No se: kiem tra Python 3.10+, tao .venv, cai package,
rem  va tao systems.json tu file mau neu chua co.
rem ============================================================
setlocal enabledelayedexpansion

chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

cd /d "%~dp0"

echo ============================================================
echo  SAP-MCP - cai dat
echo ============================================================
echo.

rem ---- 1. tim Python 3.10+ ----
set PYBASE=
for %%C in ("py -3" "python" "python3") do (
    %%~C --version >nul 2>&1
    if not errorlevel 1 (
        for /f "tokens=2" %%V in ('%%~C --version 2^>^&1') do set VER=%%V
        for /f "tokens=1,2 delims=." %%A in ("!VER!") do (
            if %%A GEQ 3 if %%B GEQ 10 (
                if not defined PYBASE set PYBASE=%%~C
            )
        )
    )
)

if not defined PYBASE (
    echo [LOI] Khong tim thay Python 3.10 tro len.
    echo.
    echo        Tai ve tai https://www.python.org/downloads/
    echo        Khi cai nho tick "Add Python to PATH", roi chay lai install.bat
    goto :fail
)

for /f "tokens=*" %%V in ('%PYBASE% --version 2^>^&1') do echo [1/4] %%V
echo.

rem ---- 2. tao virtualenv ----
if exist ".venv\Scripts\python.exe" (
    echo [2/4] Da co .venv, dung lai.
) else (
    echo [2/4] Tao moi truong ao .venv ...
    %PYBASE% -m venv .venv
    if errorlevel 1 (
        echo [LOI] Tao .venv that bai.
        goto :fail
    )
)
set PY=.venv\Scripts\python.exe
echo.

rem ---- 3. cai package ----
echo [3/4] Cai dat phu thuoc ...
"%PY%" -m pip install --upgrade pip --quiet --disable-pip-version-check
if errorlevel 1 (
    echo [LOI] Nang cap pip that bai. Kiem tra ket noi mang hoac proxy.
    goto :fail
)
"%PY%" -m pip install -e . --disable-pip-version-check
if errorlevel 1 (
    echo [LOI] Cai dat that bai. Kiem tra ket noi mang hoac proxy.
    echo        Sau proxy cong ty, thu:
    echo            set HTTPS_PROXY=http://user:pass@proxy:port
    goto :fail
)
echo.

rem ---- 4. file cau hinh ----
if exist "systems.json" (
    echo [4/4] Da co systems.json, giu nguyen.
) else (
    copy /y "systems.example.json" "systems.json" >nul
    echo [4/4] Da tao systems.json tu file mau.
)
echo.

echo ============================================================
echo  Xong. Con hai buoc:
echo.
echo    1. Mo systems.json, dien url / client / username / password
echo       cua he SAP that. File nay nam trong .gitignore, khong bi commit.
echo.
echo    2. Chay server:   run.bat
echo       Web admin o    http://127.0.0.1:8765/
echo       MCP endpoint o http://127.0.0.1:8765/mcp
echo ============================================================
echo.
pause
endlocal
exit /b 0

:fail
echo.
pause
endlocal
exit /b 1
