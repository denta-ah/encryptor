@echo off
setlocal
title Encrypt GUI
cd /d "%~dp0"

set "PY="
set "PYW="

py -3 -c "import tkinter" >nul 2>&1
if not errorlevel 1 (
  set "PY=py -3"
  set "PYW=pyw -3"
  goto :found
)

python -c "import tkinter" >nul 2>&1
if not errorlevel 1 (
  set "PY=python"
  set "PYW=pythonw"
  goto :found
)

echo Python belum ditemukan, atau Python-nya tidak menyertakan Tkinter.
echo.
echo Pasang Python dari https://www.python.org/downloads/
echo Saat memasang, centang "Add python.exe to PATH" dan biarkan "tcl/tk" tercentang.
echo Atau jalankan di PowerShell: winget install Python.Python.3.13
echo.
pause
exit /b 1

:found
%PY% -c "import cryptography" >nul 2>&1
if not errorlevel 1 goto :run

echo Pustaka cryptography belum terpasang.
set /p "ANS=Pasang sekarang? (Y/n): "
if /I "%ANS%"=="n" exit /b 1

%PY% -m pip install -U -r "%~dp0requirements.txt"
%PY% -c "import cryptography" >nul 2>&1
if errorlevel 1 (
  echo.
  echo Pemasangan gagal. Periksa koneksi internet, lalu coba lagi.
  pause
  exit /b 1
)

:run
start "" %PYW% "%~dp0encrypt_gui.py"
endlocal
exit /b 0
