@echo off
REM Sıfır Windows PC uyumlu sarmalayıcı: Python kurulu olmasa bile TuranXCode.exe --api üzerinden çalışır.
REM Eski kurulumlarda uygulama EvrenCode.exe adını taşır; o da denenir.
REM Blok içinde %ERRORLEVEL% önceden genişlediği için argümansız "exit /b" son komutun kodunu korur.
for %%E in (TuranXCode.exe EvrenCode.exe) do (
    if exist "%LOCALAPPDATA%\Programs\EvrenCode\%%E" (
        "%LOCALAPPDATA%\Programs\EvrenCode\%%E" --api %*
        exit /b
    )
)
for %%E in (TuranXCode.exe EvrenCode.exe) do (
    where %%E >nul 2>nul && (
        %%E --api %*
        exit /b
    )
)
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 "%~dp0evren_api.py" %*
    exit /b
)
python "%~dp0evren_api.py" %*
exit /b %ERRORLEVEL%
