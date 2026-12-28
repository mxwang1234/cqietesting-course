@echo off
setlocal EnableDelayedExpansion
title ZenTao Local

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "FWD=%ROOT:\=/%"

rem ---------- 1. 不是 D:\CHANDAO 时，把配置路径改成当前目录 ----------
if /i not "%FWD%"=="D:/CHANDAO" (
  for %%F in ("%ROOT%\xampp\apache\conf\httpd.conf" "%ROOT%\xampp\mysql\my.ini" "%ROOT%\xampp\php\php.ini") do (
    if exist "%%~F" (
      powershell -NoProfile -Command "$p='%%~F'; $c=[IO.File]::ReadAllText($p); if($c -match 'D:/CHANDAO'){ [IO.File]::WriteAllText($p, $c.Replace('D:/CHANDAO','%FWD%')) }" >nul 2>nul
    )
  )
)

rem ---------- 2. 没启动就启动 Apache / MySQL ----------
netstat -an 2>nul | findstr /c:":80 " | findstr /c:"LISTENING" >nul
if errorlevel 1 (
  if exist "%ROOT%\xampp\apache\bin\httpd.exe" start "" /min "%ROOT%\xampp\apache\bin\httpd.exe"
)
netstat -an 2>nul | findstr /c:":3306 " | findstr /c:"LISTENING" >nul
if errorlevel 1 (
  if exist "%ROOT%\xampp\mysql\bin\mysqld.exe" start "" /min "%ROOT%\xampp\mysql\bin\mysqld.exe" --defaults-file="%ROOT%\xampp\mysql\my.ini"
)
ping -n 5 127.0.0.1 >nul

rem ---------- 3. 检测本机 IP（优先热点网段 192.168.137.x） ----------
set "IP="
set "HOTIP="
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
  set "T=%%a"
  set "T=!T: =!"
  if not "!T!"=="" (
    if not "!T:~0,4!"=="127." (
      if not "!T:~0,8!"=="169.254." (
        if not defined IP set "IP=!T!"
        if "!T:~0,12!"=="192.168.137." set "HOTIP=!T!"
      )
    )
  )
)
if defined HOTIP set "IP=%HOTIP%"

if not defined IP (
  echo 未找到可用的本机 IP，请检查网络连接。
  pause
  exit /b 1
)

set "URL=http://%IP%/zentao/"

rem ---------- 4. 输出地址 ----------
> "%ROOT%\zentao-url.txt" echo %URL%
(echo %URL%) | clip >nul 2>nul

echo.
echo  禅道访问地址：%URL%
echo.
netstat -an 2>nul | findstr /c:":80 " | findstr /c:"LISTENING" >nul
if errorlevel 1 echo [提示] 80 端口未监听，Apache 未启动成功。
netstat -an 2>nul | findstr /c:":3306 " | findstr /c:"LISTENING" >nul
if errorlevel 1 echo [提示] 3306 端口未监听，MySQL 未启动成功。
echo.
pause
