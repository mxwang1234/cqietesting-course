# 禅道 Mac 版（基于老师 CHANDAO 安装包改造）

按禅道官方「macOS 源码包安装」方式，把老师 Windows 一键包改造成 macOS 可运行版本，**完全独立的文件夹，不改动原 `CHANDAO` 目录，也不改系统 Apache 配置**。

## 复用了老师包的哪些内容

| 内容 | 来源 | 说明 |
|---|---|---|
| 禅道 18.0 开源版 PHP 源码 | `CHANDAO/xampp/zentao` | 原样复制到 `zentao/`，仅 `config/my.php` 的数据库端口由 3306 改为 3307 |
| 预置数据库（含 39 位学号账号与产品数据） | `CHANDAO/xampp/mysql/data-seed.zip` | 解压到 `mysql/data/`，保留老师预置数据 |
| 学生账号密码清单 | `CHANDAO/学生账号密码清单.txt`、`禅道学生账号清单.csv` | 原样复制 |

## 替换了哪些 Windows 组件

| 老师 Windows 包 | macOS 对应 |
|---|---|
| `xampp/apache/bin/httpd.exe` | macOS 自带 Apache 2.4（独立 `config/httpd.conf`，监听 8088） |
| `xampp/php/php7ts.dll` + `php7apache2_4.dll` | Homebrew `php@8.1` + PHP-FPM（Unix socket） |
| `xampp/mysql/bin/mysqld.exe`（MariaDB 10.4） | Homebrew `mariadb@10.6`（数据目录兼容 10.4 种子，监听 3307） |
| `生成禅道访问地址.bat` | `start.sh` / `stop.sh` |

使用独立端口 **8088 / 3307**：本机 3306 已被其它 MySQL 占用，避免冲突；不影响系统已运行的任何服务。

## 使用

```bash
cd /Users/yyeong/CHANDAO_MAC
./start.sh     # 首次启动会初始化服务，输出访问地址并写入 zentao-url.txt
./stop.sh      # 停止 Apache / PHP-FPM / MariaDB
```

- 访问地址：`http://localhost:8088/zentao/`（脚本也会显示本机 IP 地址并写入 `zentao-url.txt`）
- 登录账号：**你的学号**，密码 `Zentao2026`；管理员 `admin` / `Zentao2026`
- PyCharm TestCaseRunner 禅道配置：地址填 `http://localhost:8088/zentao`（或 `http://本机IP:8088/zentao`，结尾不带 `/api.php`），账号学号，密码同上，产品 ID `1`

## 依赖

依赖已通过 Homebrew 安装（`mariadb@10.6`、`php@8.1`），禅道运行目录与端口均为独立配置。若换机器需先执行：

```bash
brew install mariadb@10.6 php@8.1
```

## 排查

- 启动失败先看 `logs/` 下的 `mysql_error.log`、`php-fpm.log`、`apache_error.log`
- 首次启动 MariaDB 10.6 读取 10.4 数据目录会自动做格式兼容；若数据库损坏，删除 `mysql/data` 后重新运行 `./start.sh` 会重新解压老师种子
- 若 8088 端口被占用，改 `config/httpd.conf` 中的 `Listen` 与 `ServerName`，以及 `start.sh` 中 `HTTP_PORT`

## 目录位置说明

本目录放在主目录 `/Users/yyeong/CHANDAO_MAC` 而不是 `Documents` 下：macOS 系统自带 Apache 受隐私保护限制，无法读取 `Documents` 内的配置文件与站点目录。目录内 `brew/`、`brew-shim/` 是安装过程中产生的临时目录，禅道运行不依赖它们，可自行删除以节省空间。
