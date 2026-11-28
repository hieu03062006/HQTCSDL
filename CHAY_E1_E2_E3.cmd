@echo off
cd /d "%~dp0"
echo ===== THI NGHIEM E1 - E2 - E3 =====
echo Can bat MySQL (localhost:3306) va MongoDB (localhost:27017) truoc khi chay.
echo.
set "PY=py -3"
%PY% --version >nul 2>&1
if errorlevel 1 set "PY=python"
%PY% -c "import pymongo, mysql.connector, matplotlib, numpy" >nul 2>&1
if errorlevel 1 (
  echo Dang cai thu vien Python...
  %PY% -m pip install pymongo mysql-connector-python matplotlib numpy
  if errorlevel 1 goto fail
)
set "N=100000"
set /p "N=Chon so ban ghi 100000 hoac 300000 [100000]: "
set /p "MYSQL_PASSWORD=Nhap mat khau MySQL cua user root: "
echo.
%PY% load_data.py %N%
if errorlevel 1 goto fail
if "%N%"=="300000" (
  %PY% run_e1_e2_e3_300k.py
  if errorlevel 1 goto fail
  %PY% plot_charts_300k.py
) else (
  %PY% run_e1_e2_e3_100k.py
  if errorlevel 1 goto fail
  %PY% plot_charts_100k.py
)
if errorlevel 1 goto fail
echo.
echo HOAN TAT. Ket qua va bieu do nam trong thu muc results\E1_E2_E3
pause
exit /b 0
:fail
echo.
echo CHAY LOI - doc thong bao loi o tren.
pause
exit /b 1
