@echo off
cd /d "%~dp0"
set "E4_PY=py -3"
%E4_PY% --version >nul 2>&1
if errorlevel 1 set "E4_PY=python"
%E4_PY% -c "import pymongo" >nul 2>&1
if errorlevel 1 (
  %E4_PY% -m pip install pymongo
  if errorlevel 1 goto done
)
%E4_PY% run_E4_MongoDB_100K.py
:done
pause
