# 脚本 · 249970706-代原恺

老师于 2026-12-30 为每位学生新增的 `脚本/` 目录，用于存放本人的接口测试 / 性能测试脚本。依据 `req-review-suite/docs/造口访问系统-接口文档与接口用例设计指导.html` 与《实验4 性能测试报告》「提高性能测试脚本设计能力」的要求整理。

## 脚本清单

| 文件 | 用途 |
|---|---|
| `患者术后随访管理系统接口测试用例-249970706-代原恺.jmx` | JMeter 5.6.3 测试计划：6 个线程组、113 个接口用例、113 个响应断言（与 `作业文档/` 下同名文件一致） |
| `run_interface_test.bat` | Windows 非 GUI 一键执行（01～05 组），生成 `result/interface.jtl` 与 HTML 报告 |

线程组：`01_系统管理接口（SYS-01~05）`、`02_组织管理接口（ORG-01~09）`、`03_随访管理接口（FOL-01~10）`、`04_消息管理接口（MSG-01~05）`、`05_安全与越权接口（异常场景）`、`06_性能场景_200并发（默认禁用，按需启用）`。

「用户定义的变量」：`host=localhost`、`port=8091`、`protocol=http`、`apiPrefix=/api`，以及 `adminUser/adminPwd`、`nurseUser/nursePwd`。采样器用 `${__P(host,${host})}` 写法，GUI 直接运行按变量生效，命令行可用 `-Jhost=` / `-Jport=` 覆盖。

## 运行前提

1. 启动造口后端服务（默认 `http://localhost:8091`；接口文档 `http://localhost:8080/swagger-ui.html`、`/v2/api-docs`）。
2. 安装 Apache JMeter 5.6.3，把 `bin` 加入 `PATH`。
3. 先执行 `00_公共前置` 登录取得 `token` / `nurseToken`（写入 JMeter 全局属性），再依次执行 01～05 组。

## 执行方式

```bat
REM 接口用例（非 GUI）
run_interface_test.bat

REM 或等价命令
jmeter -n -t "患者术后随访管理系统接口测试用例-249970706-代原恺.jmx" -Jhost=localhost -Jport=8091 -l result\interface.jtl -e -o result\interface-report
```

**性能场景（06 组）**：该线程组在 jmx 中为 `enabled="false"`，需先在 JMeter GUI 中右键启用并保存，压测时再指定并发：

```bat
jmeter -n -t "患者术后随访管理系统接口测试用例-249970706-代原恺.jmx" -Jhost=localhost -Jport=8091 -Jthreads=200 -Jramp=10 -l result\perf.jtl -e -o result\perf-report
```

按《实验4 性能测试报告》与课堂口径判定：并发 100/200、响应时间 <1s（或 P95 ≤ 1000ms）、正确率 ≥99%、TPS ≥20/s、无 5xx；聚合报告中记录总请求数、错误率、平均/90%/95%/最小/最大响应时间与吞吐量。性能结论受本机 4C/8G 单机环境限制，仅作参考值。

## 结果文件

`result/` 为本地运行产物（`.jtl` 与 HTML 报告），已由本目录 `.gitignore` 排除，不提交入库。
