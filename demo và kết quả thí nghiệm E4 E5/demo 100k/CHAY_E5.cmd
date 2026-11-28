@echo off
cd /d "%~dp0"
set "E5_PY=py -3"
%E5_PY% --version >nul 2>&1
if errorlevel 1 set "E5_PY=python"
%E5_PY% -c "import pymongo, mysql.connector" >nul 2>&1
if errorlevel 1 (
  %E5_PY% -m pip install pymongo mysql-connector-python
  if errorlevel 1 goto done
)
for %%f in (run_E5_*.py) do %E5_PY% "%%f"
:done
pause
