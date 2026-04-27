@echo off
chcp 65001 >nul
echo === Buhotch Setup ===

:: Find Python
set PYTHON=
for %%p in (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "C:\Python313\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
    "C:\Python310\python.exe"
) do (
    if exist %%p (
        set PYTHON=%%p
        goto :found
    )
)

:: Try py launcher
py --version >nul 2>&1
if %errorlevel%==0 (
    set PYTHON=py
    goto :found
)

echo [ERR] Python не найден.
echo Скачай с https://www.python.org/downloads/
echo При установке отметь "Add Python to PATH"
pause
exit /b 1

:found
echo [OK] Python: %PYTHON%

:: Install deps
echo.
echo Устанавливаю зависимости...
%PYTHON% -m pip install flask pymongo --quiet
if %errorlevel% neq 0 (
    echo [ERR] pip install failed
    pause
    exit /b 1
)
echo [OK] Зависимости установлены

:: Run
echo.
echo Запускаю Flask...
echo Открой браузер: http://localhost:5000
echo Для остановки нажми Ctrl+C
echo.
%PYTHON% app.py
pause
