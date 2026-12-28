# UC-FOL-04 问题库查询与维护（接口测试用例）

## 基本信息

| 项目 | 内容 |
|---|---|
| 用例编号 | UC-FOL-04-I |
| 用例名称 | 问题库查询与维护（接口测试用例） |
| 所属模块 | 随访管理 |
| 优先级 | 中 |
| 编写人 | 249971111-何星润 |
| 编写日期 | 2026-12-24 |

## 前置条件

- 服务已启动，已获取护士令牌

## 测试步骤

1. 以 POST 请求 `POST /api/recordProblem/queryBaseProblemByPage`，提交 pageNum、pageSize、keyword
2. 请求 `GET /api/recordProblem/all`
3. 以 POST 请求 `/addProblem` 新增问题，再请求 `/updateProblem` 修改
4. 请求 `GET /queryDetailProblem/1` 查询详情

## 预期结果

1. 分页返回 200 与 `records`，筛选生效
2. 全量接口返回全部问题，数量与分页总数一致
3. 新增与修改均返回成功
4. 详情返回 200，字段完整

## 实际结果

- 未执行

## 备注

- 被测接口：`/queryBaseProblemByPage`、`/all`、`/addProblem`、`/updateProblem`、`/queryDetailProblem/{id}`
- 关联性能用例：UC-FOL-04 问题库查询与维护性能验证
