# 学生操作指南 · PyCharm 图形界面版

本指南假设你已安装 PyCharm。全程点按钮操作为主，个别同步步骤用内置终端。

> **前提：仓库是 Public（公开）**，不需要老师加协作者、不需要邀请邮件。
> 准备步骤：注册 GitHub 账号 → **Fork 到自己账号** → 再做下面的第一步；另外把用户名报给老师登记成绩即可。详见《学生操作手册》第零部分。

**本课程采用 Fork + PR 流程**：你先把老师的仓库 Fork 到自己账号，之后**所有克隆、提交、推送都在你自己的 fork 上**，写完从网页发起 Pull Request 申请合入老师原仓库。你的提交永远不会误改老师的 `main`。

| 角色 | 地址 |
|---|---|
| 你的 fork（日常用） | `https://github.com/你的用户名/cqietesting-course.git` |
| 老师原仓库（只用来同步最新内容） | `https://github.com/mxwang1234/cqietesting-course.git` |

---

## 一、Fork 并克隆自己的副本（只做一次）

0. 先在网页上打开 `https://github.com/mxwang1234/cqietesting-course`，点右上角 **Fork** → Owner 选自己的账号 → **Create fork**。
1. 打开 PyCharm，在欢迎界面点 **Get from VCS**
   （若已打开项目：`File → New → Project from Version Control`）。
2. Version control 选 **Git**。
3. URL 填**你自己 fork 的地址**：`https://github.com/你的用户名/cqietesting-course.git`
4. Directory 选一个本地存放路径，点 **Clone**。
5. 首次 Push 弹出 **Connect to GitHub** 登录窗口时，点 **Sign in with your browser**（用浏览器登录），在打开的页面点绿色 **Authorize** 完成授权。
   - 若浏览器页面加载慢，刷新一次再点；也可以切到 **Token** 标签填 Personal Access Token（勾选 `repo` 权限）。
   - **GitHub 不接受账号密码**，不要填登录密码。
6. 克隆完成后，PyCharm 右下角出现 **Git** 工具窗口，左侧出现项目文件树。若提示 `Repository not found`，检查 fork 是否创建成功、URL 里的用户名有没有写错。
7. **添加上游仓库**：`Git → Manage Remotes` → 点 `+`，Name 填 `upstream`，URL 填 `https://github.com/mxwang1234/cqietesting-course.git`。这一步用来每节课同步老师合入的最新内容。

> 记牢：**`origin` = 你的 fork，`upstream` = 老师原仓库**。别把老师的地址填进 Clone 的 URL。

---

## 二、建立自己的分支（只做一次）

1. 在 PyCharm 底部点 **Git** 工具窗口 → 上方 **Branches** 按钮（或右下角分支名）。
2. 点 **New Branch**。
3. 分支名填 `学号-姓名`，和你在 `students/` 下的文件夹名一致，例如 `249970243-赵泽宇`，点 Create。
   （建议用学号或拼音，避免中文分支名在部分环境出现编码问题。）
4. 确认右下角分支名已变成你自己的分支。

> 之后每次都在这个分支上写用例，不要切回 main 写。

---

## 三、建立自己的文件夹（只做一次）

1. 在左侧文件树右键 `students` 目录 → `New → Directory`，起名 `学号-姓名`。
2. 在该文件夹内新建 `README.md`，照示例填写个人信息和模块清单。
3. 在文件夹内新建 `cases` 目录，再按模块建子目录（如 `01-系统管理`、`02-组织管理`、`03-随访管理`、`04-消息管理`）。

---

## 四、日常写用例（每周重复）

1. **先同步老师仓库**：老师合入别人的作业后，你的 fork 不会自动更新。在内置终端（**Alt+F12**）执行：
   ```
   git fetch upstream
   git checkout main
   git merge upstream/main
   git checkout 学号-姓名
   git merge main
   ```
   或 `Git → Fetch` 后手动把 `upstream/main` 合并进来。
2. **写用例**：复制 `templates/测试用例模板.md` 到你的模块目录，按模板填写。
3. **提交**：
   - 按 `Ctrl+K`（或点工具栏的 Commit 勾图标）打开提交窗口。
   - 勾选你改动的文件。
   - 提交信息按格式写：`[用例] 学号-姓名 - 简述`，例如 `[用例] 2024001-张三 - 新增随访记录用例`。
   - 点 **Commit**。
4. **推送**：按 `Ctrl+Shift+K`（或点工具栏的 Push 箭头），确认目标是 `origin`、分支是你自己的分支，把提交推到**自己的 fork**。

---

## 五、发起合并请求（Pull Request）

推送后，在浏览器里操作：

1. 打开**你自己的 fork** 页面 `https://github.com/你的用户名/cqietesting-course`，点 **Contribute → Open pull request**（或页面上方绿色的 **Compare & pull request**）。
2. 确认方向：
   - **base**：`mxwang1234/cqietesting-course` 的 `main`（老师原仓库）
   - **compare**：`你的用户名/cqietesting-course` 的 `学号-姓名`（你的 fork 分支）
   - 别选反；必要时点 "compare across forks" 切换
3. 标题写清本次提交内容，如 `249970243-赵泽宇 第3节课 提交随访管理用例`，点 **Create pull request**。
4. 等待教师审核合并。**只由老师点 Merge**，不要自己合并，也不要向老师原仓库 push。
5. 若上节课的 PR 还没合并，继续 push 到同一个分支即可，PR 会自动更新，不用重复新建。

---

## 六、常见问题

- **Pull 时提示冲突**：说明别人改了同一文件。只改自己文件夹一般不会有冲突；若出现，先点 `Merge` 解决，或找教师协助，不要强行 Push。
- **Push 被拒绝**：先 Pull 再 Push；如果是往 `main` 推，请改成推自己的分支（`main` 由老师统一合入）。
- **克隆时提示 Repository not found / 网页 404**：仓库是 Public，正常不该出现 404。检查地址拼写、fork 是否建好；若老师已把仓库临时关闭（改回 Private），未登录就会显示 404，属正常。
- **不小心克隆了老师的仓库**：`Git → Manage Remotes` 把 `origin` 的 URL 改成自己 fork 的地址（不会丢已有改动），再补一个 `upstream` 指向老师仓库。
- **fork 的 main 落后 / PR 有冲突**：先按第四部分第 1 步同步 `upstream`，再合并到自己的分支，Push 后 PR 自动更新。
- **PR 里选不到老师原仓库**：在 PR 页面顶部把 base repository 切到 `mxwang1234/cqietesting-course`、base branch 选 `main`。
- **反复弹登录框**：确认浏览器授权时点的是绿色 Authorize 按钮；仍不行就用 Token 方式。
- **看不到 Git 工具窗口**：菜单 `View → Tool Windows → Git` 打开。
- **提交信息写错了**：提交窗口里可以 Amend（修改上次提交），但推送后不建议改。

---

## 七、快捷操作速查

| 操作 | 快捷键 / 位置 |
|---|---|
| 提交 Commit | Ctrl+K |
| 推送 Push | Ctrl+Shift+K |
| 更新 Pull | Git → Pull |
| 切换分支 | Git → Branches |
| 管理远程仓库 | Git → Manage Remotes |
| 内置终端 | Alt+F12 |
| 查看日志 | Git → Log |
