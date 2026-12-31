# req-review-suite：需求评审 → 用例生成 → PyCharm 执行

离线运行，Python 3.8+ 仅标准库，无需 pip / gradle / 联网。操作细则见 [docs/使用指南.html](docs/使用指南.html)。

## 三个 Skill + 一个插件

| 组件 | 作用 | 产物 |
|---|---|---|
| `skills/requirement-review` | 评审需求文档，出 HTML 报告 + 评审修订版 | `*-评审报告.html`、`*-评审修订版.md` |
| `skills/testcase-generation` | 评审修订版 → 功能测试用例 | `*.testcases.json`、`*.testcases.md` |
| `skills/performance-test` | 评审修订版 → 性能测试用例 md（命令方式与功能用例相同），**内置六维评估，合格才出 case** | `<文档名>-性能测试用例.md`、`*-用例评价报告.html`；合格时另有 `.testcases.json`/`.testcases.md` |
| `plugin/pycharm-testcase-runner` | PyCharm 内按业务模块筛选执行，展示接口/性能字段，汇总报告、提禅道 | `dist/pycharm-testcase-runner.jar`（v1.2.0） |

## 快速开始（在 req-review-suite 根目录执行）

```bat
REM 1) 需求评审
python skills\requirement-review\scripts\requirement_review.py "需求文档.md"

REM 2) 生成功能测试用例 / 对性能用例 md 评估并合格出 case（只换 skill，命令形式一致）
python skills\testcase-generation\scripts\generate_testcases.py "需求文档-评审修订版.md"
python skills\performance-test\scripts\generate_perf_testcases.py "samples\造口访问系统-性能测试用例示例.md"
```

第 2 步的性能用例命令直接对学生写好的课堂模板性能用例 md（如 `samples\造口访问系统-性能测试用例示例.md`）做内置六维评估（S1~S6、4 条一票否决，规则见 `skills/performance-test/SKILL.md`）：合格才生成 `.testcases.json`（case），不合格只出用例 md 与评价报告；修订后重跑同一条命令即可，没有单独的评分命令，也不需要评审修订版。若把输入改为需求评审修订版，则先按「功能点清单」逐项生成基准、负载、稳定性、异常并发、鉴权并发五类场景的用例 md（输出到修订版同目录 `性能用例结果\`），再同样评估；接口地址不编造，须对照接口文档补全（找法见 `docs\造口访问系统-接口文档与接口用例设计指导.html`）。

常用参数：`--out-dir <目录>`、`--prefix <前缀>`、`--quiet`；评审脚本另有 `--no-revise`、`--with-data`、`--manual`。

## 插件安装与构建

- 安装：PyCharm → Settings → Plugins → Install Plugin from Disk… 选 `plugin\pycharm-testcase-runner\dist\pycharm-testcase-runner.jar` → 重启；旧版 1.1.1 先卸载。
- 构建：`cd plugin/pycharm-testcase-runner && powershell -ExecutionPolicy Bypass -File build.ps1`（JDK 11+，自动查找本机 JDK 与 PyCharm lib）。
- 配置：Settings → 测试用例执行与禅道（地址、账号、密码、产品ID、模块ID）。

## 验证状态

- 需求评审样例通过（97.8 分）、反面样例退回修改（52.3 分）；功能用例 46 条门禁通过。
- 性能用例链路实测：评审修订版 → 20 条性能测试用例 md → 六维评分；10 条造口实测范例见 `samples\造口访问系统-性能测试用例示例.md`。
- 插件 v1.2.0 文件层实测：新用例与旧版 V1 用例加载、业务模块筛选、详情区接口/性能信息、执行回写均正常；PyCharm 界面点击与禅道真实提单未做联调。
