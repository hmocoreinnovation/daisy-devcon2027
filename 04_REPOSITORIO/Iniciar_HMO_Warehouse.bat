@echo off
title HMO Warehouse 3.0 - Diseno Preliminar
echo ========================================================
echo         HMO Warehouse 3.0 - Diseno Preliminar
echo ========================================================
echo.

:: Cambiar al directorio del script (soporta unidades locales y de red UNC)
cd /d "%~dp0" 2>nul
pushd "%~dp0" 2>nul

set "PY_EXE="

:: 1. Probar ruta de Python 3.12 del usuario actual
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)

:: 2. Probar ruta estática de Alberto Sanchez
if not defined PY_EXE (
    if exist "C:\Users\alberto.sanchez\AppData\Local\Programs\Python\Python312\python.exe" (
        set "PY_EXE=C:\Users\alberto.sanchez\AppData\Local\Programs\Python\Python312\python.exe"
    )
)

:: 3. Probar ruta en Program Files
if not defined PY_EXE (
    if exist "C:\Program Files\Python312\python.exe" (
        set "PY_EXE=C:\Program Files\Python312\python.exe"
    )
)

:: 4. Probar Python por defecto en PATH
if not defined PY_EXE (
    for /f "tokens=*" %%i in ('where python 2^>nul') do (
        if not defined PY_EXE set "PY_EXE=%%i"
    )
)

if not defined PY_EXE (
    echo [ERROR] No se encontro ninguna instalacion de Python disponible.
    echo Asegurese de tener instalado Python 3.12.
    echo.
    pause
    goto :clean_exit
)

echo Iniciando HMO Warehouse con:
echo %PY_EXE%
echo.

"%PY_EXE%" app.py
set "EXIT_CODE=%errorlevel%"

if "%EXIT_CODE%" neq "0" (
    echo.
    echo ========================================================
    echo La aplicacion finalizo con codigo de salida: %EXIT_CODE%
    echo Revise el mensaje anterior o el archivo app_crash.log
    echo ========================================================
    echo.
    pause
)

:clean_exit
popd 2>nul
