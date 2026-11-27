@echo off
cd /d "%~dp0"
set "BENCH_PY=py -3"
%BENCH_PY% --version >nul 2>&1
if errorlevel 1 set "BENCH_PY=python"
%BENCH_PY% -c "import pymongo, mysql.connector" >nul 2>&1
if errorlevel 1 (
  %BENCH_PY% -m pip install pymongo mysql-connector-python
  if errorlevel 1 goto fail
)
%BENCH_PY% E4_mysql.py
if errorlevel 1 goto fail
%BENCH_PY% E4_mongo.py
if errorlevel 1 goto fail
%BENCH_PY% E5.py
if errorlevel 1 goto fail
echo HOAN TAT CAC THI NGHIEM DA CHON.
pause
exit /b 0
:fail
echo CHAY LOI - luu thong bao loi de kiem tra.
pause
exit /b 1
