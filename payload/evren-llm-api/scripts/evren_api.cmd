@echo off
REM Sıfır Windows PC uyumlu sarmalayıcı: Python kurulu olmasa bile EvrenCode.exe --api üzerinden çalışır.
if exist "%LOCALAPPDATA%\Programs\EvrenCode\EvrenCode.exe" (
    "%LOCALAPPDATA%\Programs\EvrenCode\EvrenCode.exe" --api %*
    exit /b %ERRORLEVEL%
)
where EvrenCode.exe >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    EvrenCode.exe --api %*
    exit /b %ERRORLEVEL%
)
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 "%~dp0evren_api.py" %*
    exit /b %ERRORLEVEL%
)
python "%~dp0evren_api.py" %*
exit /b %ERRORLEVEL%
