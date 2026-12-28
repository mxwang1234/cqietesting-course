# UC-ORG-05 患者列表分页查询（接口测试用例）

## 基本信息

| 项目 | 内容 |
|---|---|
| 用例编号 | UC-ORG-05-I |
| 用例名称 | 患者列表分页查询（接口测试用例） |
| 所属模块 | 组织管理 |
| 优先级 | 高 |
| 编写人 | 249971111-何星润 |
| 编写日期 | 2026-12-24 |

## 前置条件

- 服务已启动，已获取护士令牌
- 患者数据已初始化

## 测试步骤

1. 以 POST 请求 `POST /api/basePatientInfo/page`
2. 以 POST 请求 `POST /api/basePatientInfo/queryPatientByPage`，提交组合筛选条件
3. 分别提交空条件、单条件、组合条件请求
4. 提交越界页与超大 pageSize 请求

## 预期结果

1. 分页返回 200 与 `records`，字段完整
2. 组合筛选精确命中，多表关联无重复行
3. 空条件返回全量分页；单条件与组合条件结果符合预期
4. 越界返回空列表，超大 pageSize 被限制或正常返回，不报错

## 实际结果

- 未执行

## 备注

- 被测接口：`POST /api/basePatientInfo/page`、`POST /api/basePatientInfo/queryPatientByPage`
- 关联性能用例：UC-ORG-05 患者列表分页查询性能验证
- 说明：最高频读接口，需重点断言分页字段与响应时间
