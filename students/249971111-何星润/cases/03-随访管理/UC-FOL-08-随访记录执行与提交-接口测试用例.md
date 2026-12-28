# UC-FOL-08 随访记录执行与提交（接口测试用例）

## 基本信息

| 项目 | 内容 |
|---|---|
| 用例编号 | UC-FOL-08-I |
| 用例名称 | 随访记录执行与提交（接口测试用例） |
| 所属模块 | 随访管理 |
| 优先级 | 高 |
| 编写人 | 249971111-何星润 |
| 编写日期 | 2026-12-24 |

## 前置条件

- 服务已启动，已获取护士令牌
- 患者、模板、题目数据已初始化

## 测试步骤

1. 以 POST 请求 `POST /api/basePatientInfo/queryPatientByPage` 提取患者 ID 落变量 pid
2. 以 POST 请求 `POST /api/recordFollowUp/queryBasicRecordByPage`，提交 patientId 与 status
3. 以 POST 请求 `POST /api/recordFollowUp/releaseRecord`，提交 patientId、node 与 answers 数组
4. 重复提交同一 releaseRecord 请求
5. 提交 answers 为空或缺必填答案的请求

## 预期结果

1. 分页返回患者记录并成功提取 pid
2. 随访记录分页返回 200 与 `records`
3. 发布返回成功，记录状态为已完成
4. 重复提交仅生成一条记录或返回幂等提示
5. 缺必填返回参数校验失败，不生成记录

## 实际结果

- 未执行

## 备注

- 被测接口：`/queryBasicRecordByPage`、`/releaseRecord`、`/deleteRecord/{id}`
- 关联性能用例：UC-FOL-08 随访记录执行与提交性能验证
- 说明：写压力最重接口，断言口径 HTTP 200 且 `success=true`
