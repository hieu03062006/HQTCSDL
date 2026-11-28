@echo off
cd /d "%~dp0"
set "E4_PY=py -3"
%E4_PY% --version >nul 2>&1
if errorlevel 1 set "E4_PY=python"
%E4_PY% -c "import mysql.connector" >nul 2>&1
if errorlevel 1 (
  %E4_PY% -m pip install mysql-connector-python
  if errorlevel 1 goto done
)
%E4_PY% run_E4_MySQL_100k.py
:done
pause
