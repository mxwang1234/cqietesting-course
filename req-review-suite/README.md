# req-review-suite：需求评审 → 用例生成 → PyCharm 执行提缺陷

一套可离线运行的企业级测试工程套件，由两个 Skill 与一个 PyCharm 插件组成：

| 组件 | 作用 | 关键产物 |
|---|---|---|
| `skills/requirement-review` | 六维规则引擎评审需求，找规则/定义不合理处，出 HTML 报告 + 修订版需求说明，自校验 12 项 | `*-评审报告.html`、`*-评审数据.json`、`*-评审修订版.md` |
| `skills/testcase-generation` | 只吃评审通过的修订版，按等价类/边界值/状态迁移/场景法生成用例，过 11 项门禁 | `*.testcases.json`、`*.testcases.md` |
| `plugin/pycharm-testcase-runner` | PyCharm 内展示前置/步骤/预期/执行情况/执行结果，标记通过(绿)/未通过(红)/跳过(灰)，一键提禅道缺陷 | `dist/pycharm-testcase-runner.jar` |

> 本套件位于仓库的 `cqietesting-course/req-review-suite/` 目录，可整体拷贝离线使用，不改动课程其他目录。使用说明见 [docs/使用指南.html](docs/使用指南.html)，原理与规则见 [docs/需求评审到用例执行.html](docs/需求评审到用例执行.html)。

## 目录结构

```
req-review-suite/
├─ skills/
│  ├─ requirement-review/
│  │  ├─ SKILL.md                        工作流、门禁、禁止项
│  │  ├─ references/
│  │  │  ├─ 评审规则库.md                六维规则编号、判据、评分与门禁
│  │  │  ├─ HTML报告规范.md              报告 8 章节、配色、自校验要求
│  │  │  ├─ 自校验清单.md                SC-01~SC-12
│  │  │  └─ 修订版规范.md                修订版文档章节与表述规则
│  │  └─ scripts/requirement_review.py   规则引擎（Python 3.8+，仅标准库）
│  └─ testcase-generation/
│     ├─ SKILL.md
│     ├─ references/
│     │  ├─ 用例设计方法.md
│     │  ├─ 用例文档格式.md              插件解析依据（字段名不可改）
│     │  └─ 用例质量门禁.md              TC-SC-01~TC-SC-11
│     └─ scripts/generate_testcases.py
├─ plugin/pycharm-testcase-runner/
│  ├─ src/main/java/com/cqie/testcase/   Java 11 源码，零第三方依赖
│  ├─ src/main/resources/META-INF/plugin.xml
│  ├─ build.ps1 / build.sh               离线构建（javac + jar）
│  ├─ dist/pycharm-testcase-runner.jar   已构建产物
│  └─ README.md                          安装、使用、禅道配置、限制
├─ samples/
│  ├─ 医护基本信息需求细化文档-示例.md            质量较好的样例
│  ├─ 随访任务管理-测试用例式-反面示例.md         套用用例模板的坏样例（触发阻断）
│  └─ 评审结果/                                  跑出来的报告、修订版、用例
└─ docs/
   ├─ 需求评审到用例执行.html          投屏用（原理、规则、权威来源与 Skill 写法）
   ├─ 使用指南.html                    手把手操作手册（含插件安装截图）
   └─ images/                         指南截图（安装插件 3 张：齿轮菜单、选择 jar、设置页入口）
```

## 环境要求

- Python 3.8+（脚本只用标准库，无需 pip 安装）
- JDK 11+（构建插件用，本机为 JDK 25，`--release 11` 编译）
- PyCharm 2021.2 及以上均可（插件 `since-build 212`、`until-build="999.*"`，兼容 2024+ / 2026.3 的 263.* 等新版本）
- 不需要 gradle、不需要联网

## 快速开始

> **所有脚本都要在套件根目录 `req-review-suite` 下执行。** 命令里的 `skills/...`、`scripts/...`、`samples/...` 是相对**当前终端目录**的路径；如果终端停在 `D:\` 或用户目录，直接敲 `python skills\...` 会报 `can't open file 'D:\skills\...': No such file or directory`，先 `cd` 进套件根目录，或者把脚本和文档都写成完整路径（含中文/空格时加双引号）。

```bash
cd cqietesting-course/req-review-suite

# 1) 评审需求：出报告 + 数据 + 修订版（通过/有条件通过自动生成修订版）
python skills/requirement-review/scripts/requirement_review.py "samples/医护基本信息需求细化文档-示例.md"

# 2) 用修订版生成用例（默认输出到修订版同目录的 用例结果/）
python skills/testcase-generation/scripts/generate_testcases.py "samples/评审结果/医护基本信息需求细化文档-示例-评审修订版.md"

# 3) 打开插件加载的用例文件（IDE 内操作）
#    samples/评审结果/用例结果/医护基本信息需求细化文档-示例-评审修订版.testcases.json
```

**常用参数（写在脚本和文档路径后面）**

| 脚本 | 参数 | 作用 |
|---|---|---|
| `requirement_review.py` | `--out-dir <目录>` | 指定评审输出目录（默认文档同目录 `评审结果/`） |
| `requirement_review.py` | `--no-revise` | 只出评审报告，不生成修订版 md |
| `requirement_review.py` | `--with-data` | 额外输出评审数据 json |
| `requirement_review.py` | `--manual manual.json` | 并入人工复核结论 |
| `requirement_review.py` | `--quiet` | 只打印一行结论 |
| `generate_testcases.py` | `--out-dir <目录>` | 指定用例输出目录（默认修订版同目录 `用例结果/`） |
| `generate_testcases.py` | `--prefix <前缀>` | 自定义用例编号前缀 |
| `generate_testcases.py` | `--force` | 跳过「必须是评审修订版」检查（不推荐） |

示例：`python skills\requirement-review\scripts\requirement_review.py "你的需求文档.md" --no-revise --quiet`

> **修改后再评审会自动对比：** 只有评审结论为「退回修改」时才保存需求原文快照；整改后重新评审时，报告会自动增加「与上次评审对比」章节：结论/总分/问题数前后变化、已解决/新增/仍存在的问题，以及需求 md 的逐行修改差异。通过后不保留旧快照。

Windows 上 Python 输出中文如出现乱码，脚本已设置 UTF-8 输出；仍异常时执行 `chcp 65001`。

## 产物一览（样例实测数据）

| 样例 | 结论 | 总分 | 问题 | 用例 |
|---|---|---|---|---|
| 医护基本信息需求细化文档-示例 | 通过 | 97.8 | 一般 2 / 建议 1 | 46 条，门禁 11 项全通过 |
| 随访任务管理-测试用例式-反面示例 | 退回修改 | 52.3 | 阻断 1 / 严重 15 / 一般 9 / 建议 1 | 40 条（基于重建后的修订版） |

## 插件构建与安装

```powershell
cd plugin/pycharm-testcase-runner
powershell -ExecutionPolicy Bypass -File build.ps1   # 或：bash build.sh
```

- 可用环境变量覆盖：`JDK_HOME`、`PYCHARM_LIB`（默认自动查找本机 JDK 与已安装的 PyCharm 的 `lib`，本机为 JDK 25 + PyCharm 2021.2.1）
- 安装：PyCharm → Settings → Plugins → 齿轮 → Install Plugin from Disk… → 选 `dist/pycharm-testcase-runner.jar` → 重启（jar 不用解压，直接选它）
- 配置：Settings → 测试用例执行与禅道（禅道地址、账号、密码、产品ID、模块ID）
- 禅道调用：`POST /api.php/v1/tokens` 取 token → `POST /api.php/v1/products/{产品ID}/bugs` 提缺陷

## 验证状态（如实说明）

已验证：

- 两个脚本在样例上跑通，评审自校验 12 项、用例门禁 11 项全部通过；反面样例正确判为「退回修改」并退出码 1
- 插件源码 `javac --release 11` 编译无错误，jar 内含 `META-INF/plugin.xml` 与 30 个 class，`plugin.xml` 结构合法且引用的 6 个类均在包内
- 插件文件层实测：读取 46 条用例、回写状态/实际结果/执行人/时间、保留 `meta` 与 `qualityGate`、中文无损坏
- `build.ps1` 与 `build.sh` 均实际执行通过

未验证：

- 插件在 PyCharm 界面内的点击级验证（工具窗口渲染、按钮交互、禅道真实提单）——首次使用请按 README 五步逐条试
- 禅道真实服务端联调（接口按禅道 v1 REST 规范实现，需用实际环境确认字段与权限）

## 规则与门禁速查

- 评审结论：有阻断 → 退回修改；严重 ≥5 或总分 <60 → 退回修改；严重 ≥1 或总分 <80 → 有条件通过；否则通过
- 评审自校验失败退出码 3，不生成结论；用例门禁失败退出码 3；输入不是修订版退出码 2
- 用例状态仅四种：`未执行` / `通过` / `未通过` / `跳过`，插件按此上色并回写
