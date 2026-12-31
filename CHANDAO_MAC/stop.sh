#!/bin/bash
# 停止 CHANDAO_MAC 的 Apache / PHP-FPM / MariaDB（不影响系统其它服务）
BASE="$(cd "$(dirname "$0")" && pwd)"

stop_by_pid() {
  local name="$1" pidfile="$2"
  if [ -f "$pidfile" ]; then
    local pid
    pid="$(cat "$pidfile" 2>/dev/null)"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" && echo "[停止] $name (PID $pid)"
    fi
    rm -f "$pidfile"
  fi
}

stop_by_pid "Apache"   "$BASE/tmp/httpd.pid"
stop_by_pid "PHP-FPM"  "$BASE/tmp/php-fpm.pid"
stop_by_pid "MariaDB"  "$BASE/mysql/mysql.pid"
rm -f "$BASE/tmp/php-fpm.sock" "$BASE/mysql/mysql.sock"
echo "[完成] 禅道 Mac 版已停止"
