@echo off
chcp 65001 >nul
set "HERE=%~dp0"
if "%~1"=="" (
  python "%HERE%verify_execution.py"
) else (
  python "%HERE%verify_execution.py" %*
)
echo.
pause
