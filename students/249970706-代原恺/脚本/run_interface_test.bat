@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem ==== Interface test plan (JMeter 5.6.3, non-GUI) ====
rem Usage: double click, or call from cmd with optional -Jhost= / -Jport=
rem Requirements: JMeter bin directory in PATH; backend running at localhost:8091

for %%F in (*.jmx) do set "JMX=%%~fF"
if not defined JMX (
  echo [ERROR] No .jmx file found in %~dp0
  exit /b 1
)

where jmeter >nul 2>nul
if errorlevel 1 (
  echo [ERROR] jmeter not found. Add JMeter 5.6.3 bin to PATH.
  exit /b 1
)

if not exist "result" mkdir "result"
echo Running: %JMX%
jmeter -n -t "%JMX%" -Jhost=localhost -Jport=8091 -Jthreads=1 -Jramp=1 -l "result\interface.jtl" -e -o "result\interface-report"
echo Done. JTL: result\interface.jtl   HTML: result\interface-report\index.html
endlocal
