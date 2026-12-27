@echo off
setlocal
set "DIR=%~dp0"
if exist "%DIR%release\gpu-mama.pyz" (
  set "APP=%DIR%release\gpu-mama.pyz"
) else if exist "%DIR%gpu-mama.pyz" (
  set "APP=%DIR%gpu-mama.pyz"
) else (
  echo gpu-mama.pyz not found. Run "python build_zipapp.py" first.
  exit /b 1
)
where python >nul 2>nul
if %errorlevel%==0 (
  python "%APP%" %*
) else (
  py -3 "%APP%" %*
)
endlocal
