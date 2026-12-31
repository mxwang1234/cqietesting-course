# developer_testcase / 249970706-代原恺

本目录为**供开发自测用的未执行用例**：把 12.28～12.30 三个批次生成的测试用例（`.testcases.json` + `.testcases.md`）按日期镜像一份，供 PyCharm TestCaseRunner 插件加载后执行、回写结果并提交禅道缺陷。

**所有用例状态均为「未执行」**，`actual`、`executor`、`executedAt`、`bugId`、`deviceId`、`signature` 全部为空；执行结果（含签名与缺陷编号）只保存在 `students/249970706-代原恺/` 下的正式提交目录，本目录不存放执行后版本。

| 子目录 | 模块 | 用例数 | 文件数 |
|---|---|---|---|
| `20261228_tester_testcase/` | 随访记录 + 基础域 6 模块（用户管理、医院管理、科室管理、医护基本信息管理、参数配置、患者列表） | 419 | 14 |
| `20261229_tester_testcase/` | 第②批 8 个模块（家属管理、患者基本信息管理、手术信息管理、录入手术信息、调查问卷管理、问卷题目管理、量表管理与量表题目、随访计划与扫码绑定） | 434 | 16 |
| `20261230_tester_testcase/` | 第③批 5 个模块（出院宣教、调查问卷记录、宣教知识管理、公益活动发布、人工咨询） | 267 | 10 |
| **合计** | **20 个模块** | **1120** | **40** |

## 文件说明

- `*.testcases.json`：插件加载与执行回写的用例数据，字段遵循 `req-review-suite/skills/testcase-generation/references/用例文档格式.md`。
- `*.testcases.md`：人读版用例清单与逐条明细，由同一工具链的 `render_md` 生成，「执行情况」列为「未执行」。
- `说明.md`：目录用途与提交口径说明。

## 使用方式

1. PyCharm 安装 `req-review-suite/plugin/pycharm-testcase-runner/dist/pycharm-testcase-runner.jar`（v1.2.0）。
2. 在插件中选择本目录下的 `.testcases.json` 加载，按业务模块筛选执行。
3. 执行后插件回写 `status` / `actual` / `executor` / `studentId` / `executedAt` / `deviceId` / `signature` / `bugId`，未通过用例提交禅道。
4. **正式执行结果请提交到 `students/249970706-代原恺/` 对应批次目录与 `20261231_testcase_execution/`，不要覆盖本目录的未执行版本。**
