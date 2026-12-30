@echo off
setlocal EnableDelayedExpansion
title ZenTao Local

rem ============================================================
rem  学生本地禅道一键启动
rem  所有路径都按当前所在目录动态生成，不写死盘符/目录；
rem  仓库中只保留模板(config-templates)，运行时生成实际配置。
rem ============================================================

rem 如需改端口，只改下面两行（默认 80 / 3306）
set "HTTP_PORT=80"
set "MYSQL_PORT=3306"

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "FWD=%ROOT:\=/%"
set "TPL=%ROOT%\config-templates"

if not exist "%TPL%\httpd.conf" (
  echo [错误] 缺少配置模板目录：%TPL%
  echo 请确认从代码仓完整拉取了 CHANDAO 目录。
  pause
  exit /b 1
)
if not exist "%ROOT%\xampp\apache\bin\httpd.exe" goto :MISSING_FILES
if not exist "%ROOT%\xampp\mysql\bin\mysqld.exe" goto :MISSING_FILES
if not exist "%ROOT%\xampp\php\php.exe" goto :MISSING_FILES
if not exist "%ROOT%\xampp\zentao\index.html" goto :MISSING_FILES

rem ---------- 1. 按当前路径生成运行时配置 ----------
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText('%TPL%\httpd.conf'); $t=$t.Replace('__CHANDAO_ROOT__','%FWD%').Replace('__HTTP_PORT__','%HTTP_PORT%'); [IO.File]::WriteAllText('%ROOT%\xampp\apache\conf\httpd.conf',$t,(New-Object Text.UTF8Encoding($false)))"
if errorlevel 1 goto :CFGFAIL
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText('%TPL%\php.ini'); $t=$t.Replace('__CHANDAO_ROOT__','%FWD%'); [IO.File]::WriteAllText('%ROOT%\xampp\php\php.ini',$t,(New-Object Text.UTF8Encoding($false)))"
if errorlevel 1 goto :CFGFAIL
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText('%TPL%\my.ini'); $t=$t.Replace('__CHANDAO_ROOT__','%FWD%').Replace('__MYSQL_PORT__','%MYSQL_PORT%'); [IO.File]::WriteAllText('%ROOT%\xampp\mysql\my.ini',$t,(New-Object Text.UTF8Encoding($false)))"
if errorlevel 1 goto :CFGFAIL

rem ---------- 2. 准备运行时目录 ----------
for %%D in ("%ROOT%\xampp\apache\conf\sites" "%ROOT%\xampp\apache\logs" "%ROOT%\xampp\php\logs" "%ROOT%\xampp\tmp" "%ROOT%\xampp\htdocs" "%ROOT%\xampp\zentao\tmp" "%ROOT%\xampp\zentao\www\data\upload" "%ROOT%\xampp\zentao\www\data\image" "%ROOT%\xampp\zentao\www\data\course") do (
  if not exist "%%~D" mkdir "%%~D" >nul 2>nul
)

rem ---------- 3. 首次运行：解压数据库种子包（约 1~20 秒）----------
if not exist "%ROOT%\xampp\mysql\data\mysql" (
  echo [初始化] 首次运行，正在解压本地数据库，请稍候...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ROOT%\xampp\mysql\data-seed.zip' -DestinationPath '%ROOT%\xampp\mysql' -Force"
  if not exist "%ROOT%\xampp\mysql\data\mysql" (
    echo [错误] 数据库文件解压失败。请检查磁盘空间，或确认路径中不含特殊字符。
    pause
    exit /b 1
  )
)

rem ---------- 4. 没启动就启动 Apache / MySQL ----------
netstat -an 2>nul | findstr /c:":%HTTP_PORT% " | findstr /c:"LISTENING" >nul
if errorlevel 1 (
  start "" /min "%ROOT%\xampp\apache\bin\httpd.exe" -d "%ROOT%\xampp\apache" -f "%ROOT%\xampp\apache\conf\httpd.conf"
)
netstat -an 2>nul | findstr /c:":%MYSQL_PORT% " | findstr /c:"LISTENING" >nul
if errorlevel 1 (
  start "" /min "%ROOT%\xampp\mysql\bin\mysqld.exe" --defaults-file="%ROOT%\xampp\mysql\my.ini"
)

echo [启动] 正在等待 Apache 与 MySQL 就绪...
set /a WAIT=0
set "HTTP_OK="
set "MYSQL_OK="
:WAITLOOP
netstat -an 2>nul | findstr /c:":%HTTP_PORT% " | findstr /c:"LISTENING" >nul && set "HTTP_OK=1"
netstat -an 2>nul | findstr /c:":%MYSQL_PORT% " | findstr /c:"LISTENING" >nul && set "MYSQL_OK=1"
if defined HTTP_OK if defined MYSQL_OK goto :READY
set /a WAIT+=1
if !WAIT! GEQ 30 goto :NOTREADY
ping -n 2 127.0.0.1 >nul
goto :WAITLOOP

:NOTREADY
echo.
if not defined MYSQL_OK echo [错误] MySQL 未能在 %MYSQL_PORT% 端口启动，请查看：%ROOT%\xampp\mysql\mysql_error
if not defined HTTP_OK echo [错误] Apache 未能在 %HTTP_PORT% 端口启动，请查看：%ROOT%\xampp\apache\logs
echo 常见原因：
echo   1. 80 / 3306 端口被其它程序（如 IIS、迅雷、其它 MySQL）占用，先关闭占用程序后重试；
echo   2. 所在目录含有中文或空格，请把仓库放到纯英文路径（如 D:\cqietesting-course）；
echo   3. 曾手动改坏过配置，可删除 xampp\apache\conf\httpd.conf、xampp\php\php.ini、xampp\mysql\my.ini 后重新双击本脚本。
pause
exit /b 1

rem ---------- 5. 检测本机 IP（热点网段优先） ----------
:READY
set "IP="
set "BEST=0"
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
  set "T=%%a"
  set "T=!T: =!"
  if not "!T!"=="" (
    if not "!T:~0,4!"=="127." (
      if not "!T:~0,8!"=="169.254." (
        set "SC=1"
        if "!T:~0,3!"=="10." set "SC=2"
        if "!T:~0,8!"=="192.168." set "SC=3"
        if "!T:~0,12!"=="192.168.137." set "SC=4"
        if !SC! GTR !BEST! (
          set "BEST=!SC!"
          set "IP=!T!"
        )
      )
    )
  )
)

if not defined IP (
  echo 未找到可用的本机 IP，请检查网络连接。
  pause
  exit /b 1
)

set "URL=http://%IP%/zentao/"
if not "%HTTP_PORT%"=="80" set "URL=http://%IP%:%HTTP_PORT%/zentao/"

> "%ROOT%\zentao-url.txt" echo %URL%
(echo %URL%) | clip >nul 2>nul

echo.
echo  ============================================================
echo   禅道访问地址：%URL%
echo   本机访问也可用：http://localhost:%HTTP_PORT%/zentao/
echo  ============================================================
echo.
echo  提示：
echo   - 地址已复制到剪贴板，并写入 zentao-url.txt
echo   - 首次启动如弹出 Windows 防火墙提示，请勾选“允许访问”
echo   - 账号信息见 CHANDAO\学生账号密码清单.txt
echo.
pause
exit /b 0

:MISSING_FILES
echo [错误] CHANDAO\xampp 下的运行文件不完整，请重新 git pull 拉取最新代码仓。
pause
exit /b 1

:CFGFAIL
echo [错误] 生成运行时配置失败，请重试或检查 PowerShell 是否可用。
pause
exit /b 1
