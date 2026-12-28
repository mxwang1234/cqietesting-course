# UC-MSG-02 公益活动发布与查询（接口测试用例）

## 基本信息

| 项目 | 内容 |
|---|---|
| 用例编号 | UC-MSG-02-I |
| 用例名称 | 公益活动发布与查询（接口测试用例） |
| 所属模块 | 消息管理 |
| 优先级 | 中 |
| 编写人 | 249971111-何星润 |
| 编写日期 | 2026-12-24 |

## 前置条件

- 服务已启动，已获取管理员令牌
- 活动数据已初始化

## 测试步骤

1. 以 POST 请求 `POST /api/activeInfo/queryByPage`，请求体含 pageNum、pageSize
2. 请求 `GET /api/activeInfo/selectKnowledgeById/1` 查询活动详情
3. 以 POST 请求 `/addActive` 新增活动
4. 以 POST 请求 `/updateActive` 修改活动
5. 提交缺少必填字段的新增请求

## 预期结果

1. 分页返回 200 与活动列表
2. 详情返回 200，字段完整
3. 新增返回成功并可在列表查到
4. 更新返回成功，查询为新值
5. 缺必填返回参数校验失败

## 实际结果

- 未执行

## 备注

- 被测接口：`/queryByPage`、`/selectKnowledgeById/{id}`、`/addActive`、`/updateActive`、`/deleteById/{id}`
- 关联性能用例：UC-MSG-02 公益活动发布与查询性能验证
