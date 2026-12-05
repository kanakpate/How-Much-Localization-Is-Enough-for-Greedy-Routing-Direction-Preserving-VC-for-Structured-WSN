@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Verify manuscript results

echo ============================================================
echo  Verify shipped results against the manuscript
echo ============================================================
echo  Folder: %CD%
echo.
echo  This reads the CSV files already in Results\.
echo  Printed manuscript tables are in Results\manuscript_tables\.
echo  It does not rerun the experiments and it does not edit those files.
echo.

call :find_python
if not defined PY (
    echo Could not find Python 3.9 or newer.
    echo Install Python from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
)
echo  Python: %PY%
echo.

%PY% -c "import numpy, pandas" >nul 2>&1
if errorlevel 1 (
    echo NumPy or pandas is missing. Installing requirements...
    echo.
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Installation failed. Run this file again after Python is available.
        pause
        exit /b 1
    )
    echo.
)

echo Running the manuscript checker...
echo.
%PY% experiments\validate_manuscript_results.py
set "RC=%ERRORLEVEL%"

echo.
echo ============================================================
if "%RC%"=="0" (
    echo  All manuscript checks passed.
) else (
    echo  The checker finished. FAIL is a difference from the printed
    echo  manuscript, not a crash, and the CSV files were not changed.
    echo.
    echo  Open differences from the last regeneration:
    echo    - VCap-style baseline and its bootstrap interval
    echo    - supplemental noise point estimates at 40, 50, 75, and 100%%
    echo    - supplemental obstacle means in Table 10
    echo.
    echo  Any other FAIL is unexpected.
    echo  A full regeneration, which takes much longer, is:
    echo    python experiments\run_reproducibility.py --full
)
echo ============================================================
echo.
pause
exit /b %RC%

:find_python
set "PY="
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
    if not errorlevel 1 (
        set "PY=py -3"
        exit /b 0
    )
)
where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
    if not errorlevel 1 (
        set "PY=python"
        exit /b 0
    )
)
where python3 >nul 2>&1
if not errorlevel 1 (
    python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
    if not errorlevel 1 (
        set "PY=python3"
        exit /b 0
    )
)
exit /b 1
