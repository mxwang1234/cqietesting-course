$ErrorActionPreference = "Stop"

# 离线构建 PyCharm 插件：javac + jar，不依赖 gradle 与网络。
# 自动查找本机 JDK 与 PyCharm 的 lib 目录；可用环境变量 JDK_HOME、PYCHARM_LIB 指定。

$here = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1) 查找 javac：JDK_HOME -> JAVA_HOME -> PATH
$javac = $null
foreach ($cand in @($env:JDK_HOME, $env:JAVA_HOME)) {
  if ($cand) {
    $exe = Join-Path $cand "bin\javac.exe"
    if (Test-Path $exe) { $javac = $exe; break }
  }
}
if (-not $javac) {
  $cmd = Get-Command javac.exe -ErrorAction SilentlyContinue
  if ($cmd) { $javac = $cmd.Source }
}
if (-not $javac) {
  throw "找不到 javac：请安装 JDK 11+，并设置环境变量 JDK_HOME 指向 JDK 安装目录"
}
$jdkHome = Split-Path -Parent (Split-Path -Parent $javac)
$jarExe = Join-Path $jdkHome "bin\jar.exe"

# 2) 查找 PyCharm 的 lib：PYCHARM_LIB -> 常见安装位置
$ideLib = $env:PYCHARM_LIB
if (-not $ideLib) {
  $roots = @()
  if ($env:ProgramFiles) { $roots += (Join-Path $env:ProgramFiles "JetBrains") }
  if (${env:ProgramFiles(x86)}) { $roots += (Join-Path ${env:ProgramFiles(x86)} "JetBrains") }
  if ($env:LOCALAPPDATA) {
    $roots += (Join-Path $env:LOCALAPPDATA "Programs")
    $roots += (Join-Path $env:LOCALAPPDATA "JetBrains")
  }
  foreach ($root in $roots) {
    if (-not (Test-Path $root)) { continue }
    $hit = Get-ChildItem -Path $root -Directory -ErrorAction SilentlyContinue |
      Where-Object { $_.Name -match 'PyCharm' -and (Test-Path (Join-Path $_.FullName "lib")) } |
      Sort-Object Name -Descending | Select-Object -First 1
    if ($hit) { $ideLib = Join-Path $hit.FullName "lib"; break }
  }
  # 再扫各磁盘根目录下名字含 PyCharm / JetBrains 的目录（最多下钻一层）
  if (-not $ideLib) {
    foreach ($drive in (Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Root -match '^[A-Za-z]:' })) {
      $dirs = Get-ChildItem -Path $drive.Root -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'pycharm|jetbrains' }
      foreach ($d in $dirs) {
        if (Test-Path (Join-Path $d.FullName "lib")) { $ideLib = Join-Path $d.FullName "lib"; break }
        $sub = Get-ChildItem -Path $d.FullName -Directory -ErrorAction SilentlyContinue |
          Where-Object { $_.Name -match 'pycharm' -and (Test-Path (Join-Path $_.FullName "lib")) } |
          Sort-Object Name -Descending | Select-Object -First 1
        if ($sub) { $ideLib = Join-Path $sub.FullName "lib"; break }
      }
      if ($ideLib) { break }
    }
  }
}
if (-not $ideLib -or -not (Test-Path $ideLib)) {
  throw "找不到 PyCharm 的 lib 目录：请设置环境变量 PYCHARM_LIB 指向 PyCharm 安装目录下的 lib"
}

$classes = Join-Path $here "build\classes"
$dist = Join-Path $here "dist"
if (Test-Path $classes) { Remove-Item -Recurse -Force $classes }
New-Item -ItemType Directory -Force -Path $classes, $dist | Out-Null

$srcRoot = Join-Path $here "src\main\java"
$sources = Get-ChildItem -Recurse -Path $srcRoot -Filter *.java | ForEach-Object { $_.FullName }
Write-Host "编译 $($sources.Count) 个源文件..." -ForegroundColor Cyan

& $javac --release 11 -encoding UTF-8 -nowarn -cp "$ideLib\*" -d $classes $sources
if ($LASTEXITCODE -ne 0) { throw "编译失败" }

$manifest = Join-Path $here "build\MANIFEST.MF"
@(
  "Manifest-Version: 1.0",
  "Implementation-Title: pycharm-testcase-runner",
  "Implementation-Version: 1.0.0"
) | Set-Content -Path $manifest -Encoding ASCII

$jarPath = Join-Path $dist "pycharm-testcase-runner.jar"
if (Test-Path $jarPath) { Remove-Item -Force $jarPath }
& $jarExe cfm $jarPath $manifest -C $classes . -C (Join-Path $here "src\main\resources") .
if ($LASTEXITCODE -ne 0) { throw "打包失败" }

Write-Host "构建完成：$jarPath" -ForegroundColor Green
Write-Host "安装：PyCharm -> Settings -> Plugins -> 齿轮 -> Install Plugin from Disk... 选择该 jar，重启。"
