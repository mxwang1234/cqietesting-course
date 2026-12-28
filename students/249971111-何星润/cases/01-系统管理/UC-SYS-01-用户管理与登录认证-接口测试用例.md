# UC-SYS-01 用户管理与登录认证（接口测试用例）

## 基本信息

| 项目 | 内容 |
|---|---|
| 用例编号 | UC-SYS-01-I |
| 用例名称 | 用户管理与登录认证（接口测试用例） |
| 所属模块 | 系统管理 |
| 优先级 | 高 |
| 编写人 | 249971111-何星润 |
| 编写日期 | 2026-12-24 |

## 前置条件

- 后端服务 8080 与 Nginx 8091 已启动
- JMeter 5.6.3 已安装，测试计划已建全局变量 HOST/PORT/CTX
- 管理员账号 15088889999/123456 有效

## 测试步骤

1. 以 POST 请求 `/api/baseUserInfo/login`，请求体 `{"phone":"15088889999","password":"123456"}`，JSON 格式
2. 用 JSON 提取器从登录响应 `$.data.token` 提取令牌落变量 token，供后续请求以 `?token=${token}` 携带
3. 分别以错误密码、空账号空密码、未注册手机号请求登录接口
4. 携带有效 token 请求 `GET /api/baseUserInfo/getMyInfo`；再以 `token=INVALID` 请求同一接口
5. 携带 token 请求 `GET /api/baseUserInfo/loginOut`，随后用原 token 再次请求 getMyInfo
6. 以 POST 请求 `/api/baseUserInfo/page`，请求体 `{"pageNum":1,"pageSize":10,"roleCode":"005222"}`
7. 以 POST 请求 `/api/baseAdmin/register`，分别提交重复手机号与缺少姓名的请求体
8. 为每个请求添加响应断言，校验 HTTP 200 与响应体关键字段

## 预期结果

1. 登录接口返回 HTTP 200，响应含 `data.token`，令牌被正确提取而非默认值 NOTOKEN
2. 错误密码与空值请求返回业务失败标识（如 `success=false`），不返回有效令牌
3. getMyInfo 返回 `success=true` 且含用户信息；INVALID 令牌返回登录失效类错误码
4. loginOut 返回 200；退出后原 token 请求被判为未登录
5. 用户分页返回 `data.records` 数组，分页字段完整，角色过滤生效
6. 重复手机号返回已注册提示；缺姓名返回参数校验失败提示，均不落库
7. 全部请求 HTTP 状态为 200，断言无失败；令牌传递链路正确，无 401 或空指针 500

## 实际结果

- 未执行

## 备注

- 对应文档：需求规格说明书 2.1 系统管理；接口契约以实际抓包为准
- 被测接口：`POST /api/baseUserInfo/login`、`GET /api/baseUserInfo/getMyInfo`、`GET /api/baseUserInfo/loginOut`、`POST /api/baseUserInfo/page`、`POST /api/baseAdmin/register`、`POST /api/baseUserInfo/updateStatusByIds`
- 说明：本系统令牌通过 URL query 传递，非 HTTP Header，脚本须按此配置
- 关联性能用例：UC-SYS-01 用户管理与登录认证性能验证（JMX 可直接复用）
