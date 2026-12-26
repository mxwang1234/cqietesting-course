# 测试用例执行器（PyCharm 插件）

读取 `testcase-generation` 技能生成的 `.testcases.json`，在 IDE 内完成用例执行记录，并把未通过用例一键提交到禅道。

## 安装

1. 构建（已提供可直接安装的 jar：`dist/pycharm-testcase-runner.jar`）
   - PowerShell：`powershell -ExecutionPolicy Bypass -File build.ps1`
   - Git Bash：`bash build.sh`
2. PyCharm → `Settings` → `Plugins` → 齿轮 → `Install Plugin from Disk…` → 选择 `dist/pycharm-testcase-runner.jar`
3. 重启 PyCharm，右侧出现 `TestCaseRunner` 工具窗口

构建依赖：JDK 11+（`JDK_HOME`）、PyCharm 安装目录的 `lib`（`PYCHARM_LIB`）。不联网、不需要 gradle。

## 使用

| 操作 | 说明 |
|---|---|
| 顶部工具栏 | 两行蓝色按钮：第一行「打开用例文件」+ 带浅蓝底的文件/统计信息块（文件：xxx.json　共 N 条｜通过 x｜未通过 y｜跳过 z｜未执行 w）；第二行「刷新、**汇总报告**、**全部汇总**、**禅道配置**、提交禅道缺陷、测试连接」 |
| 汇总报告（当前文件） | 点「汇总报告」在用例文件同目录生成 `<用例文件名>-执行汇总.html`（白底）并在编辑器打开：总览卡片、执行状态环形饼图、各模块完成情况条形图、模块执行明细表（已完成/进行中/未开始、完成率、通过率） |
| 全部汇总（可选文件） | 点「全部汇总」先扫描项目内全部 `*.testcases.json`（跳过 `.` 开头目录、build、dist、node_modules），弹出**勾选对话框**（列出相对路径与用例条数，默认全选，支持全选/取消全选）；确认后在项目根目录生成 `全部用例执行汇总.html`（白底）：总览卡片、**模块完成情况总览（进度条+状态）**、整体环形饼图、跨文件各模块条形图、**各用例文件·模块明细**、**用例文件汇总表**、**全部用例清单表** |
| 模块总览 | 单文件「汇总报告」和「全部汇总」都在卡片下方第一时间给出「模块完成情况总览」：模块、总数、通过、未通过、跳过、未执行、完成率进度条、状态徽标（已完成/进行中/未开始） |
| 打开用例文件 | 选择 `.testcases.json`；也可在编辑器中直接双击该文件自动加载并弹出工具窗口，或 `Tools → 打开测试用例文件`；`View → Tool Windows → TestCaseRunner` / `Tools → 显示测试用例执行面板` 可手动打开面板 |
| 用例表格 | 勾选（首列复选框，表头可全选） / 编号 / 标题 / 优先级 / 类型 / 执行情况 / 实际结果 / 缺陷编号 / 操作（每行末尾的 通过 / 未通过 / 跳过 / 重置 实心色块按钮） |
| 详情区 | 默认占约 45% 高度，选中一条后显示：**执行情况、执行结果（实际）在最上面**，下面依次是前置条件、测试步骤、预期结果；可上下滚动 |
| 标记状态 | 点每行末尾的「通过 / 未通过 / 跳过 / 重置」只改该行。整行变色：通过绿 / 未通过红 / 跳过橙 / 未执行白底；按钮实心色块+白字（绿 / 红 / 橙 / 灰），当前状态对应的按钮颜色加深加粗表示亮起；同时回写 `status`、`executor`、`executedAt` |
| 实际结果 | 表格该列可直接双击编辑，编辑后立即回写文件 |
| 提交禅道缺陷 | 对当前选中行弹窗确认标题、严重程度、优先级，自动带上前置条件、步骤、预期、实际；未配置时自动打开配置页 |
| 外观 | 面板固定白底深色字（不跟随 IDE 暗色主题） |

状态值固定四种：`未执行`、`通过`、`未通过`、`跳过`。Markdown 用例文件为只读兜底模式，只能查看不能标记。

## 禅道配置

`Settings` → `测试用例执行与禅道`：

| 字段 | 示例 |
|---|---|
| 禅道地址 | `http://127.0.0.1:8080` 或 `http://zentao.example.com` |
| 登录账号 / 密码 | 用于获取 API token 的禅道账号 |
| 产品ID | 提缺陷所属产品，如 `1` |
| 模块ID | 可留空 |
| 默认严重程度 | `1` 致命 / `2` 严重 / `3` 一般 / `4` 建议 |
| 默认优先级 | `1` 最高 / `2` 高 / `3` 中 / `4` 低 |

调用链：

1. `POST {地址}/api.php/v1/tokens`，body `{"account":"...","password":"..."}`，取回 `token`
2. `POST {地址}/api.php/v1/products/{产品ID}/bugs`，Header `Token: <token>`，body 含 `title`、`severity`、`pri`、`type`、`steps`、`product`、`module`
3. 从响应体取 `id` 写回用例的 `bugId`

点「测试连接」可只做第 1 步，验证地址、账号、网络是否通。

## 已知限制（请如实告知学生）

- 密码明文保存在 IDE 配置目录 `cqie-testcase-zentao.xml`，仅适用于教学与内网环境
- 适配 `since-build 212`（PyCharm 2021.2.x）；更高版本需调整 `plugin.xml` 的 `until-build` 后重编
- 已验证：Java 编译通过、jar 内含 `META-INF/plugin.xml` 与全部 class、JSON 读写回环正确；**未在 IDE 内做人工点击验证**，首次使用请按住上面的步骤逐条试
- 插件只回写用例模型内字段，自定义扩展字段会原样保留但不显示

## 目录

```
src/main/java/com/cqie/testcase/   Java 源码（Java 11，零第三方依赖）
src/main/resources/META-INF/plugin.xml
build.ps1 / build.sh               离线构建脚本
dist/pycharm-testcase-runner.jar   构建产物
```
