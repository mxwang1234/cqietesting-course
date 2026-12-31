#!/bin/bash
# 禅道 18.0 macOS 一键启动（复用老师 CHANDAO 包内的禅道源码与 MariaDB 种子数据）
BASE="$(cd "$(dirname "$0")" && pwd)"
MARIADBD="/opt/homebrew/opt/mariadb@10.6/bin/mariadbd"
MARIADB="/opt/homebrew/opt/mariadb@10.6/bin/mariadb"
PHPFPM="/opt/homebrew/opt/php@8.1/sbin/php-fpm"
HTTPD="/usr/sbin/httpd"
HTTP_PORT=8088
DB_PORT=3307

echo "============================================================"
echo " 禅道 Mac 版启动  (Apache $HTTP_PORT / MariaDB $DB_PORT)"
echo "============================================================"

mkdir -p "$BASE"/{htdocs,logs,tmp,mysql}
mkdir -p "$BASE/zentao/www/data"/{upload,image,course} "$BASE/zentao/tmp"
chmod -R 777 "$BASE/zentao/www/data" "$BASE/zentao/tmp"
if [ ! -d "$BASE/mysql/data/mysql" ]; then
  echo "[初始化] 解压老师提供的数据库种子..."
  unzip -q -o "/Users/yyeong/Documents/pj/cqietesting-course/CHANDAO/xampp/mysql/data-seed.zip" -d "$BASE/mysql"
fi

for f in "$MARIADBD" "$PHPFPM" "$HTTPD"; do
  if [ ! -x "$f" ]; then
    echo "[错误] 缺少依赖：$f"
    echo "请先执行：brew install mariadb@10.6 php@8.1"
    exit 1
  fi
done

# 1. MariaDB（独立端口 3307 与独立数据目录，不影响系统已有 MySQL）
if ! "$MARIADB" --defaults-file="$BASE/config/my.cnf" --protocol=tcp -h 127.0.0.1 -P "$DB_PORT" -u root -e "SELECT 1" >/dev/null 2>&1; then
  echo "[启动] MariaDB 10.6 (数据目录 $BASE/mysql/data)..."
  nohup "$MARIADBD" --defaults-file="$BASE/config/my.cnf" >"$BASE/logs/mysql_stdout.log" 2>&1 &
  for i in $(seq 1 30); do
    if "$MARIADB" --defaults-file="$BASE/config/my.cnf" --protocol=tcp -h 127.0.0.1 -P "$DB_PORT" -u root -e "SELECT 1" >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
fi
if ! "$MARIADB" --defaults-file="$BASE/config/my.cnf" --protocol=tcp -h 127.0.0.1 -P "$DB_PORT" -u root -e "SELECT 1" >/dev/null 2>&1; then
  echo "[错误] MariaDB 启动失败，请查看 $BASE/logs/mysql_error.log"
  exit 1
fi
echo "[就绪] MariaDB 已监听 127.0.0.1:$DB_PORT"

# 2. PHP-FPM 8.1
if [ ! -S "$BASE/tmp/php-fpm.sock" ]; then
  echo "[启动] PHP-FPM 8.1..."
  "$PHPFPM" -y "$BASE/config/php-fpm.conf" -c "$BASE/config/php.ini"
fi
for i in $(seq 1 15); do
  [ -S "$BASE/tmp/php-fpm.sock" ] && break
  sleep 1
done
if [ ! -S "$BASE/tmp/php-fpm.sock" ]; then
  echo "[错误] PHP-FPM 启动失败，请查看 $BASE/logs/php-fpm.log"
  exit 1
fi
echo "[就绪] PHP-FPM socket 已生成"

# 3. 系统自带 Apache 2.4（独立配置，监听 8088，不改系统 /etc/apache2）
if ! curl -s -o /dev/null "http://127.0.0.1:$HTTP_PORT/zentao/" 2>/dev/null; then
  echo "[启动] Apache 2.4 (端口 $HTTP_PORT)..."
  "$HTTPD" -f "$BASE/config/httpd.conf" -k start 2>&1 | grep -v "already running" || true
fi
for i in $(seq 1 15); do
  if curl -s -o /dev/null "http://127.0.0.1:$HTTP_PORT/zentao/" ; then
    break
  fi
  sleep 1
done

URL="http://localhost:$HTTP_PORT/zentao/"
IP="$(ipconfig getifaddr en0 2>/dev/null || true)"
[ -n "$IP" ] && URL="http://$IP:$HTTP_PORT/zentao/"
printf '%s\n' "$URL" > "$BASE/zentao-url.txt"

echo ""
echo "============================================================"
echo " 禅道访问地址：$URL"
echo " 本机也可访问：http://localhost:$HTTP_PORT/zentao/"
echo " 登录账号：你的学号    密码：Hzpfxf7901"
echo " 管理员：admin         密码：Hzpfxf7901"
echo " 地址已写入 $BASE/zentao-url.txt"
echo " 停止服务：./stop.sh"
echo "============================================================"
