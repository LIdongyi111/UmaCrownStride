@echo off
setlocal
if exist "%~dp0CrownStride\CrownStride.exe" (
  start "" "%~dp0CrownStride\CrownStride.exe"
  exit /b 0
)
if exist "%~dp0desktop\node_modules\electron\dist\electron.exe" (
  start "" "%~dp0desktop\node_modules\electron\dist\electron.exe" "%~dp0desktop"
  exit /b 0
)
echo [CrownStride] App binary not found.
pause
exit /b 1
