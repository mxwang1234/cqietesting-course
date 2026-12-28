# UC-MSG-01 宣教知识查询与推送（接口测试用例）

## 基本信息

| 项目 | 内容 |
|---|---|
| 用例编号 | UC-MSG-01-I |
| 用例名称 | 宣教知识查询与推送（接口测试用例） |
| 所属模块 | 消息管理 |
| 优先级 | 高 |
| 编写人 | 249971111-何星润 |
| 编写日期 | 2026-12-24 |

## 前置条件

- 服务已启动，已获取管理员令牌
- 知识数据已初始化

## 测试步骤

1. 以 POST 请求 `POST /api/knowledgePush/queryByPage`，提取首条知识 ID 落变量 kid
2. 请求 `GET /api/knowledgePush/selectKnowledgeById/${kid}` 查询详情
3. 以 POST 请求 `/addKnowledge` 新增知识，再请求 `/updateKnowledge` 修改
4. 以 POST 请求 `/updateKnowledgeStatus` 变更推送状态
5. 提交缺少标题的新增请求

## 预期结果

1. 分页返回 200 与 `data.records`，成功提取 kid
2. 详情返回 200，正文与图片字段完整
3. 新增与更新均返回成功
4. 状态变更返回成功，再次查询为新状态
5. 缺必填返回参数校验失败，不落库

## 实际结果

- 未执行

## 备注

- 被测接口：`/queryByPage`、`/selectKnowledgeById/{id}`、`/addKnowledge`、`/updateKnowledge`、`/updateKnowledgeStatus`
- 关联性能用例：UC-MSG-01 宣教知识查询与推送性能验证
