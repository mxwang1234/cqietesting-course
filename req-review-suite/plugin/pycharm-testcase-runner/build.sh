#!/usr/bin/env bash
# 离线构建 PyCharm 插件：javac + jar，不依赖 gradle 与网络。
# 自动查找本机 JDK 与 PyCharm 的 lib 目录；可用环境变量 JDK_HOME、PYCHARM_LIB 指定。
set -e

HERE="$(cd "$(dirname "$0")" && pwd)"

# 1) 查找 javac：JDK_HOME -> JAVA_HOME -> PATH
JAVAC=""
for home in "$JDK_HOME" "$JAVA_HOME"; do
  if [ -n "$home" ] && [ -x "$home/bin/javac.exe" ]; then JAVAC="$home/bin/javac.exe"; break; fi
  if [ -n "$home" ] && [ -x "$home/bin/javac" ]; then JAVAC="$home/bin/javac"; break; fi
done
if [ -z "$JAVAC" ] && command -v javac >/dev/null 2>&1; then JAVAC="$(command -v javac)"; fi
if [ -z "$JAVAC" ]; then
  echo "找不到 javac：请安装 JDK 11+，并设置环境变量 JDK_HOME 指向 JDK 安装目录"
  exit 1
fi
JAR="$(dirname "$JAVAC")/jar.exe"
[ -x "$JAR" ] || JAR="$(dirname "$JAVAC")/jar"

# 2) 查找 PyCharm 的 lib：PYCHARM_LIB -> 常见安装位置
IDE_LIB="${PYCHARM_LIB:-}"
if [ -z "$IDE_LIB" ]; then
  for d in "$LOCALAPPDATA/Programs"/PyCharm* "$LOCALAPPDATA/JetBrains"/PyCharm* "$PROGRAMFILES/JetBrains"/PyCharm*; do
    if [ -d "$d/lib" ]; then IDE_LIB="$d/lib"; break; fi
  done
fi
# 再扫各磁盘根目录下名字含 PyCharm / JetBrains 的目录（最多下钻一层）
if [ -z "$IDE_LIB" ]; then
  for root in /c /d /e /f /g /h; do
    [ -d "$root" ] || continue
    for d in "$root"/*[Pp]y[Cc]harm* "$root"/*[Jj]et[Bb]rains*; do
      [ -d "$d" ] || continue
      if [ -d "$d/lib" ]; then IDE_LIB="$d/lib"; break; fi
      for sub in "$d"/*[Pp]y[Cc]harm*; do
        if [ -d "$sub/lib" ]; then IDE_LIB="$sub/lib"; break; fi
      done
      if [ -n "$IDE_LIB" ]; then break; fi
    done
    if [ -n "$IDE_LIB" ]; then break; fi
  done
fi
if [ -z "$IDE_LIB" ] || [ ! -d "$IDE_LIB" ]; then
  echo "找不到 PyCharm 的 lib 目录：请设置环境变量 PYCHARM_LIB 指向 PyCharm 安装目录下的 lib"
  exit 1
fi
# 转成 Windows 风格路径，避免 javac 无法解析 POSIX 风格的 classpath
if command -v cygpath >/dev/null 2>&1; then
  IDE_LIB="$(cygpath -m "$IDE_LIB")"
fi

rm -rf "$HERE/build/classes"
mkdir -p "$HERE/build/classes" "$HERE/dist"

cd "$HERE"
echo "编译源文件..."
"$JAVAC" --release 11 -encoding UTF-8 -nowarn -cp "$IDE_LIB/*" \
  -d build/classes $(find src/main/java -name "*.java")

printf 'Manifest-Version: 1.0\nImplementation-Title: pycharm-testcase-runner\nImplementation-Version: 1.0.0\n' \
  > build/MANIFEST.MF

rm -f dist/pycharm-testcase-runner.jar
"$JAR" cfm dist/pycharm-testcase-runner.jar build/MANIFEST.MF \
  -C build/classes . -C src/main/resources .

echo "构建完成：$HERE/dist/pycharm-testcase-runner.jar"
echo "安装：PyCharm -> Settings -> Plugins -> 齿轮 -> Install Plugin from Disk... 选择该 jar，重启。"
