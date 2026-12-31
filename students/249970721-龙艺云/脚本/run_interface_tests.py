# -*- coding: utf-8 -*-
"""按《接口测试用例-249970721-龙艺云.md》逐条复测患者术后随访管理系统（真实接口执行）。

用法:
    python run_interface_tests.py            # 依次执行 16 个模块全部 326 条用例
    python run_interface_tests.py m1 m2      # 仅执行指定模块（调试）
执行前会依据 _repro_snapshot.json 清理上次遗留的测试数据，执行结束后同样自动清理。
"""
import glob
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = "http://localhost:8080"
BASE_UI = "http://localhost:8091"
ROOT = os.path.dirname(os.path.abspath(__file__))
STUDENT = os.path.dirname(ROOT)
EXEC_DIR = os.path.join(STUDENT, "20261231_testcase_execution")
SNAPSHOT = os.path.join(EXEC_DIR, "_repro_snapshot.json")
RESULT_JSON = os.path.join(ROOT, "复测结果-249970721-龙艺云.json")
MYSQL = [
    os.path.join(os.path.dirname(os.path.dirname(STUDENT)), "CHANDAO", "xampp", "mysql", "bin", "mysql.exe"),
    "-h127.0.0.1", "-P3307", "-uroot", "-p123456", "stoma", "-N", "-e",
]

# ---------------------------------------------------------------- 基础工具

def sql(q):
    r = subprocess.run(MYSQL + [q], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip()


def call(method, path, body=None, token=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", token)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, {"success": None, "code": "", "message": raw[:200]}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"success": False, "code": "", "message": raw[:200] or ("HTTP %s" % e.code)}
    except Exception as e:
        return 0, {"success": False, "code": "CLIENT_ERROR", "message": str(e)}


def D(res):
    st, j = res
    return j.get("data") if isinstance(j, dict) else None


def ITEMS(res):
    d = D(res)
    if isinstance(d, list):
        return d
    if isinstance(d, dict):
        for k in ("list", "records"):
            if isinstance(d.get(k), list):
                return d[k]
    return []


def CNT(res):
    d = D(res)
    if isinstance(d, list):
        return len(d)
    if isinstance(d, dict):
        if isinstance(d.get("list"), list):
            tc = d.get("totalCount")
            return tc if isinstance(tc, int) else len(d["list"])
        if isinstance(d.get("totalCount"), int):
            return d["totalCount"]
    st, j = res
    if isinstance(j, dict) and isinstance(j.get("total"), int):
        return j["total"]
    return 0


def summary(res, note=""):
    st, j = res
    if not isinstance(j, dict):
        j = {"message": str(j)}
    s = "HTTP %s, success=%s, code=%s, message=「%s」" % (
        st, j.get("success"), j.get("code"), j.get("message"))
    d = j.get("data")
    if isinstance(d, list):
        s += "，data %d 条" % len(d)
    elif isinstance(d, dict) and isinstance(d.get("list"), list):
        s += "，total=%s，返回 %d 条" % (d.get("totalCount"), len(d["list"]))
    elif isinstance(d, dict) and d:
        s += "，data 非空（%s）" % (",".join(list(d.keys())[:4]))
    if note:
        s += "；" + note
    return s


def ok_true(res):
    return isinstance(res[1], dict) and res[1].get("success") is True


def is_fail(res):
    return isinstance(res[1], dict) and res[1].get("success") is False


def msg_has(res, *words):
    m = str((res[1] or {}).get("message") or "") if isinstance(res[1], dict) else ""
    return any(w in m for w in words)


def code_is(res, c):
    return isinstance(res[1], dict) and res[1].get("code") == c


# ---------------------------------------------------------------- 结果记录

class Recorder:
    def __init__(self):
        self.cases = {}
        for f in sorted(glob.glob(os.path.join(STUDENT, "**", "*.testcases.json"), recursive=True)):
            try:
                d = json.load(open(f, encoding="utf-8"))
            except Exception:
                continue
            for c in d.get("cases", []):
                self.cases[c["id"]] = {
                    "id": c["id"], "module": d.get("meta", {}).get("module") or c.get("module"),
                    "title": c.get("title"), "expected": "；".join(c.get("expected") or []),
                    "oldStatus": c.get("status"), "oldActual": c.get("actual"),
                }
        self.results = {}
        if os.path.exists(RESULT_JSON):
            try:
                self.results = json.load(open(RESULT_JSON, encoding="utf-8")).get("results", {})
            except Exception:
                self.results = {}

    def rec(self, cid, res, ok, note=""):
        meta = self.cases.get(cid, {"id": cid, "title": "", "expected": "", "module": ""})
        st, j = res if isinstance(res, tuple) else (0, {})
        self.results[cid] = {
            "id": cid, "module": meta.get("module"), "title": meta.get("title"),
            "expected": meta.get("expected"), "status": "通过" if ok else "未通过",
            "actual": summary(res, note), "http": st,
            "oldStatus": meta.get("oldStatus"), "oldActual": meta.get("oldActual"),
            "checkedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        print(("  [%s] %s %s" % ("PASS" if ok else "FAIL", cid, note)) if not ok else "  [PASS] %s" % cid)

    def save(self, extra=None):
        out = {"generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "baseUrl": BASE_UI,
               "totalCases": len(self.cases), "executed": len(self.results), "results": self.results}
        if extra:
            out.update(extra)
        tmp = RESULT_JSON + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        os.replace(tmp, RESULT_JSON)


def cleanup_db(restore=False):
    if not os.path.exists(SNAPSHOT):
        return
    snap = json.load(open(SNAPSHOT, encoding="utf-8"))
    for t, s in snap.items():
        sql("delete from %s where id > %s;" % (t, s["max"]))
    if restore:
        restore_baseline()


def restore_baseline():
    """恢复复测过程中被系统 deleteTemplate 级联误删的基线题库数据（按 binlog 原始值精确恢复）。

    基线题目：
      2135899101475241984  1.\\t对造口的反应  008001（2 个选项 529/530）
      2135899092683980800  年龄（岁）        008002（填空，无选项）
    该函数必须幂等，重复执行不能产生重复题目/选项。
    """
    sql("insert ignore into record_problem(id, description, question_type, create_user_id, create_time, "
        "update_user_id, update_time, version) values "
        "(2135899101475241984, '1.\\\\t对造口的反应', '008001', 1, '2026-12-24 08:43:24', NULL, '2026-12-24 08:43:23', 0),"
        "(2135899092683980800, '年龄（岁）', '008002', 1, '2026-12-24 08:43:21', NULL, '2026-12-24 08:43:21', 0);")
    sql("delete from record_option where bind_problem in (2135899101475241984, 2135899092683980800) "
        "and id not in (529, 530);")
    sql("insert ignore into record_option(id, description, bind_problem, score, option_order, create_user_id, "
        "create_time, update_user_id, update_time, version) values "
        "(529, '病人对造口无兴趣／很难接受造口的存在', 2135899101475241984, NULL, 1, 1, '2026-12-24 08:43:24', NULL, '2026-12-24 08:43:23', 0),"
        "(530, '病人在护士的提议下观察并触摸造口', 2135899101475241984, NULL, 2, 1, '2026-12-24 08:43:24', NULL, '2026-12-24 08:43:23', 0);")


# ---------------------------------------------------------------- 公共夹具

def setup(ctx):
    """建立复测所需的最小公共夹具：管理员令牌、护士令牌、患者令牌。"""
    st, r = call("POST", "/baseUserInfo/login",
                 {"phoneNumber": "15088889999", "password": "123456", "loginType": "010002"})
    ctx["admin"] = (r.get("data") or {}).get("token")
    assert ctx["admin"], "管理员登录失败: %s" % r

    # 护士夹具（用户 + 档案）
    call("POST", "/baseUserInfo/save", {"userName": "zztest29_nurse", "phoneNumber": "13800139001",
                                        "hospitalId": 1, "role": "005222", "status": True}, ctx["admin"])
    nuid = sql("select id from base_user_info where phone_number='13800139001'").splitlines()[0].strip()
    ctx["nurse_user_id"] = int(nuid)
    call("POST", "/baseNurseInfo/save", {
        "userId": nuid, "nurseName": "ZZTEST29护士", "age": "1995-05-01", "sex": False,
        "departmentId": 12, "position": "Nurse", "hospitalId": 1,
        "phoneNumber": "13800139001", "userName": "zztest29_nurse"}, ctx["admin"])
    nid = sql("select id from base_nurse_info where user_id=%s order by id desc limit 1" % nuid).splitlines()[0].strip()
    ctx["nurse_id"] = int(nid)
    st, r = call("POST", "/baseUserInfo/login",
                 {"phoneNumber": "13800139001", "password": "139001", "loginType": "010002"})
    ctx["nurse"] = (r.get("data") or {}).get("token")

    # 为护士配置自动发放问卷，使患者扫码注册（enroll）可正常完成
    sql("insert into five_sheets(template_id, nurse_id, release_order) values (1905137081819201536, %s, 0);" % nuid)

    # 患者夹具（enroll 同时生成患者档案、护患关系、默认随访记录与患者令牌）
    enroll = {
        "name": "zztest29_pat", "phoneNumber": "13800139002", "sex": True, "age": "1990-01-01",
        "educationType": "01", "insuranceType": "01", "address": "ZZTEST29地址", "cityCode": "500000",
        "districtCode": "500103", "provinceCode": "500000", "residency": "01", "code": "x",
        "hospitalId": 1, "nurseId": int(nuid), "religiousStatus": False, "caregiver": "本人",
        "familyRelationships": "本人", "marriageStatus": "未婚", "openid": "zztest29_openid_pat",
        "annualIncome": "01", "profession": "其他"}
    st, er = call("POST", "/baseUserInfo/enroll", enroll, ctx["admin"])
    ctx["enroll"] = er
    ctx["patient"] = (er.get("data") or {}).get("token")
    ctx["patient_user_id"] = (er.get("data") or {}).get("userId")
    ctx["patient_id"] = int(sql("select id from base_patient_info where user_id=%s" % ctx["patient_user_id"]).splitlines()[0])
    ctx["patient_record_id"] = (er.get("data") or {}).get("recordId")
    print("夹具: nurse_id=%s nurse_user=%s patient_id=%s patient_user=%s followup=%s" % (
        ctx["nurse_id"], nuid, ctx["patient_id"], ctx["patient_user_id"], ctx["patient_record_id"]))


def find_id(res, key, value):
    for it in ITEMS(res):
        if str(it.get(key)) == str(value):
            return it.get("id")
    return None


# ================================================================ 一、用户模块
def m1(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    C = "TC-SYS-"
    # API001 登录
    r = call("POST", "/baseUserInfo/login", {"phoneNumber": "15088889999", "password": "123456", "loginType": "010002"})
    R.rec("TC-SYS-001", r, ok_true(r) and bool((D(r) or {}).get("token")))

    # API002 分页查询
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10}, A)
    R.rec("TC-SYS-002", r, ok_true(r) and CNT(r) >= 1)
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10, "userName": "admin"}, A)
    names = [x.get("userName") for x in ITEMS(r)]
    R.rec("TC-SYS-003", r, ok_true(r) and len(names) >= 1 and all(n == "admin" for n in names), "userName=%s" % names)
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10, "userName": "ZZTEST29不存在用户"}, A)
    R.rec("TC-SYS-004", r, ok_true(r) and CNT(r) == 0)
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-SYS-024", r, is_fail(r) and msg_has(r, "分页", "非法", "参数"), "pageSize=-1")
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-SYS-025", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10}, "invalid_token_xxx")
    R.rec("TC-SYS-026", r, is_fail(r) and msg_has(r, "token", "失效", "登录"))
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10}, N)
    R.rec("TC-SYS-027", r, is_fail(r) and msg_has(r, "权限", "无权", "不允许"), "护士令牌访问用户管理")

    # API003 详情
    r = call("GET", "/baseUserInfo/detail/1", None, A)
    R.rec("TC-SYS-005", r, ok_true(r) and str((D(r) or {}).get("userName")) == "admin")
    r = call("GET", "/baseUserInfo/detail/999999", None, A)
    R.rec("TC-SYS-006", r, is_fail(r) and msg_has(r, "用户不存在", "不存在"))

    # API004 新增/修改（先创建临时用户 zztest29_sys01）
    newu = {"userName": "zztest29_sys01", "phoneNumber": "13800139011", "hospitalId": 1, "role": "005888", "status": True}
    r = call("POST", "/baseUserInfo/save", newu, A)
    rq = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10, "userName": "zztest29_sys01"}, A)
    uid = None
    for x in ITEMS(rq):
        if x.get("userName") == "zztest29_sys01":
            uid = x.get("id")
    R.rec("TC-SYS-007", r, ok_true(r) and uid is not None, "新增用户id=%s" % uid)
    # 新账号默认密码（手机号后六位）登录
    r = call("POST", "/baseUserInfo/login", {"phoneNumber": "13800139011", "password": "139011", "loginType": "010002"})
    R.rec("TC-SYS-008", r, ok_true(r) and bool((D(r) or {}).get("token")))
    token_before_disable = (D(r) or {}).get("token") if ok_true(r) else None
    r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10, "userName": "zztest29_sys01"}, A)
    R.rec("TC-SYS-009", r, ok_true(r) and any(str(x.get("id")) == str(uid) for x in ITEMS(r)))

    r = call("POST", "/baseUserInfo/save", {}, A)
    R.rec("TC-SYS-010", r, is_fail(r) and msg_has(r, "不能为空", "必填", "用户名", "手机号"), "空请求体")
    r = call("POST", "/baseUserInfo/save", {"userName": "admin", "phoneNumber": "13800139012", "hospitalId": 1, "role": "005888", "status": True}, A)
    R.rec("TC-SYS-011", r, is_fail(r) and msg_has(r, "已存在", "重复"), "用户名重复 admin")
    r = call("POST", "/baseUserInfo/save", {"userName": "zztest29_sys02", "phoneNumber": "15088889999", "hospitalId": 1, "role": "005888", "status": True}, A)
    R.rec("TC-SYS-012", r, is_fail(r) and msg_has(r, "手机号已存在", "已存在", "重复"))
    r = call("POST", "/baseUserInfo/save", {"userName": "zztest29_sys03", "phoneNumber": "12345", "hospitalId": 1, "role": "005888", "status": True}, A)
    R.rec("TC-SYS-013", r, is_fail(r) and msg_has(r, "手机号", "格式"), "手机号12345")
    r = call("POST", "/baseUserInfo/save", {"userName": "zztest29_sys04", "phoneNumber": "13800139014", "hospitalId": 999999, "role": "005888", "status": True}, A)
    R.rec("TC-SYS-014", r, is_fail(r) and msg_has(r, "医院", "无效", "不存在"))
    r = call("POST", "/baseUserInfo/save", {"userName": "zztest29_sys05", "phoneNumber": "13800139015", "hospitalId": 1, "role": "999999", "status": True}, A)
    R.rec("TC-SYS-015", r, is_fail(r) and msg_has(r, "角色", "非法", "无效"))

    r = call("POST", "/baseUserInfo/save", {"id": str(uid), "userName": "zztest29_sys01", "phoneNumber": "13800139011",
                                            "hospitalId": 1, "role": "005888", "status": True}, A)
    R.rec("TC-SYS-016", r, ok_true(r))
    r = call("POST", "/baseUserInfo/save", {"id": str(uid)}, A)
    R.rec("TC-SYS-017", r, is_fail(r) and msg_has(r, "不能为空", "必填", "缺失"))
    r = call("POST", "/baseUserInfo/save", {"id": str(uid), "userName": "zztest29_sys01", "phoneNumber": "13800139011",
                                            "hospitalId": 1, "role": "005888", "status": False}, A)
    R.rec("TC-SYS-018", r, ok_true(r), "停用")
    r = call("POST", "/baseUserInfo/login", {"phoneNumber": "13800139011", "password": "139011", "loginType": "010002"})
    R.rec("TC-SYS-019", r, is_fail(r) and msg_has(r, "锁定", "停用", "禁用", "禁用"))
    if token_before_disable:
        r = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10}, token_before_disable)
    else:
        r = (0, {"success": True, "code": "", "message": "未取得停用前令牌"})
    R.rec("TC-SYS-020", r, is_fail(r) and msg_has(r, "token", "失效", "登录", "锁定", "停用"), "停用后原令牌")
    r = call("POST", "/baseUserInfo/save", {"id": str(uid), "status": True}, A)
    r2 = call("POST", "/baseUserInfo/login", {"phoneNumber": "13800139011", "password": "139011", "loginType": "010002"})
    R.rec("TC-SYS-021", r, ok_true(r) and ok_true(r2), "重新登录=%s" % ("成功" if ok_true(r2) else "失败"))

    # API005 删除
    r = call("POST", "/baseUserInfo/remove/999999", None, A)
    R.rec("TC-SYS-022", r, is_fail(r) and msg_has(r, "用户不存在", "不存在"))
    r = call("POST", "/baseUserInfo/remove/%s" % uid, None, A)
    rq = call("POST", "/baseUserInfo/page", {"currentPage": 1, "pageSize": 10, "userName": "zztest29_sys01"}, A)
    R.rec("TC-SYS-023", r, ok_true(r) and CNT(rq) == 0, "复查 total=%s" % CNT(rq))


# ================================================================ 二、医院管理
def _hosp_body(name, code, address="ZZTEST29地址", **kw):
    b = {"name": name, "code": code, "address": address, "phoneNumber": "023-12345678",
         "authorizedPerson": "admin", "authorizedBeginTime": "2026-01-01 00:00:00",
         "authorizedEndTime": "2027-01-01 00:00:00", "link": "https://example.com",
         "logoUrl": "upload/zztest.png", "sort": 0, "parentId": 0}
    b.update(kw)
    return b


def m2(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-HOSP-001", r, ok_true(r) and CNT(r) >= 2, "医院数=%s" % CNT(r))
    r = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20, "name": "重庆医科大学附属第一医院"}, A)
    ids = [str(x.get("id")) for x in ITEMS(r)]
    R.rec("TC-HOSP-002", r, ok_true(r) and "1" in ids, "ids=%s" % ids)
    r = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29不存在医院"}, A)
    R.rec("TC-HOSP-003", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-HOSP-022", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20})
    R.rec("TC-HOSP-020", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20}, "invalid_token_xxx")
    R.rec("TC-HOSP-021", r, is_fail(r) and msg_has(r, "token", "失效", "登录"))

    r = call("GET", "/medicalAuthorizedHospital/detail/1", None, A)
    d = D(r) or {}
    R.rec("TC-HOSP-004", r, ok_true(r) and bool(d.get("name")) and bool(d.get("code")))
    r = call("GET", "/medicalAuthorizedHospital/detail/999999", None, A)
    R.rec("TC-HOSP-005", r, is_fail(r) and msg_has(r, "医院不存在", "不存在"))

    # 新增合法医院
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院A", "ZZTEST29-001"), A)
    rq = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29医院A"}, A)
    hid = None
    for x in ITEMS(rq):
        if x.get("name") == "ZZTEST29医院A":
            hid = x.get("id")
    R.rec("TC-HOSP-006", r, ok_true(r) and hid is not None, "新增医院 id=%s" % hid)
    r = rq
    R.rec("TC-HOSP-007", r, ok_true(r) and any(x.get("name") == "ZZTEST29医院A" for x in ITEMS(r)))

    r = call("POST", "/medicalAuthorizedHospital/save", {}, A)
    R.rec("TC-HOSP-008", r, is_fail(r) and msg_has(r, "不能为空", "必填", "医院名称", "地址"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院A", "ZZTEST29-002"), A)
    R.rec("TC-HOSP-009", r, is_fail(r) and msg_has(r, "已存在", "重复"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院B", "ZZTEST29-001"), A)
    R.rec("TC-HOSP-010", r, is_fail(r) and msg_has(r, "已存在", "重复"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院C", "ZZTEST29-003",
             authorizedBeginTime="2027-01-01 00:00:00", authorizedEndTime="2026-01-01 00:00:00"), A)
    R.rec("TC-HOSP-011", r, is_fail(r) and msg_has(r, "日期", "时间", "区间", "开始", "结束"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院D", "ZZTEST29-004", link="ftp://bad"), A)
    R.rec("TC-HOSP-012", r, is_fail(r) and msg_has(r, "http", "链接", "格式"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院S", "ZZTEST29-005", sort=-1), A)
    R.rec("TC-HOSP-013", r, is_fail(r) and msg_has(r, "排序", "非负", "负数"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29" + "长" * 120, "ZZTEST29-006"), A)
    R.rec("TC-HOSP-014", r, is_fail(r) and msg_has(r, "长度", "超", "100"))
    r = call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院P", "ZZTEST29-008", parentId=999999), A)
    R.rec("TC-HOSP-015", r, is_fail(r) and msg_has(r, "上级", "医院", "无效", "不存在"))

    r = call("POST", "/medicalAuthorizedHospital/save", dict(_hosp_body("ZZTEST29医院A", "ZZTEST29-001", address="ZZTEST29地址改"), id=hid), A)
    rd = call("GET", "/medicalAuthorizedHospital/detail/%s" % hid, None, A)
    addr = (D(rd) or {}).get("address")
    R.rec("TC-HOSP-016", r, ok_true(r) and addr == "ZZTEST29地址改", "详情地址=%s" % addr)

    # 关联科室后删除
    call("POST", "/medicalDepartment/save", {"hospitalId": hid, "name": "ZZTEST29医院A科室"}, A)
    r = call("POST", "/medicalAuthorizedHospital/remove/%s" % hid, None, A)
    R.rec("TC-HOSP-017", r, is_fail(r) and msg_has(r, "关联", "科室", "停用", "禁止"), "医院id=%s" % hid)
    # 删除无关联临时医院
    call("POST", "/medicalAuthorizedHospital/save", _hosp_body("ZZTEST29医院TMP", "ZZTEST29-009"), A)
    rq = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29医院TMP"}, A)
    tid = None
    for x in ITEMS(rq):
        if x.get("name") == "ZZTEST29医院TMP":
            tid = x.get("id")
    r = call("POST", "/medicalAuthorizedHospital/remove/%s" % tid, None, A)
    rq2 = call("POST", "/medicalAuthorizedHospital/list", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29医院TMP"}, A)
    R.rec("TC-HOSP-018", r, ok_true(r) and CNT(rq2) == 0, "新增id=%s 复查=%s" % (tid, CNT(rq2)))
    r = call("POST", "/medicalAuthorizedHospital/remove/999999", None, A)
    R.rec("TC-HOSP-019", r, is_fail(r) and msg_has(r, "医院不存在", "不存在"))


# ================================================================ 三、科室管理
def m3(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-DEPT-001", r, ok_true(r) and CNT(r) >= 2, "科室数=%s" % CNT(r))
    r = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "胃肠外科"}, A)
    R.rec("TC-DEPT-002", r, ok_true(r) and any(x.get("name") == "胃肠外科" for x in ITEMS(r)))
    r = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29不存在科室"}, A)
    R.rec("TC-DEPT-003", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20})
    R.rec("TC-DEPT-018", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-DEPT-019", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))

    r = call("GET", "/medicalDepartment/detail/12", None, A)
    d = D(r) or {}
    R.rec("TC-DEPT-004", r, ok_true(r) and bool(d.get("name")) and bool(d.get("hospitalName", d.get("hospitalId"))))
    r = call("GET", "/medicalDepartment/detail/999999", None, A)
    R.rec("TC-DEPT-005", r, is_fail(r) and msg_has(r, "科室不存在", "不存在"))

    # 新增合法科室
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1, "name": "ZZTEST29科室A"}, A)
    rq = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29科室A"}, A)
    did = None
    for x in ITEMS(rq):
        if x.get("name") == "ZZTEST29科室A" and str(x.get("hospitalId")) == "1":
            did = x.get("id")
    R.rec("TC-DEPT-006", r, ok_true(r) and did is not None, "新增科室 id=%s" % did)
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1, "name": "ZZTEST29科室A"}, A)
    R.rec("TC-DEPT-007", r, is_fail(r) and msg_has(r, "重复", "已存在"))
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 2, "name": "ZZTEST29科室A"}, A)
    R.rec("TC-DEPT-008", r, ok_true(r))
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1}, A)
    R.rec("TC-DEPT-009", r, is_fail(r) and msg_has(r, "名称", "不能为空", "必填"))
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1, "name": "   "}, A)
    R.rec("TC-DEPT-010", r, is_fail(r) and msg_has(r, "名称", "不能为空", "无效"))
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1, "name": "<script>alert(1)</script>"}, A)
    R.rec("TC-DEPT-011", r, is_fail(r) and msg_has(r, "非法", "不安全", "字符", "不能"))
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 999999, "name": "ZZTEST29科室X"}, A)
    R.rec("TC-DEPT-012", r, is_fail(r) and msg_has(r, "医院", "停用", "不存在"))

    r = call("POST", "/medicalDepartment/updateDepartment", {"id": did, "hospitalId": 1, "name": "ZZTEST29科室A改"}, A)
    rq = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29科室A改"}, A)
    R.rec("TC-DEPT-013", r, ok_true(r) and any(str(x.get("id")) == str(did) for x in ITEMS(rq)))
    r = call("POST", "/medicalDepartment/updateDepartment", {"id": did, "hospitalId": 1}, A)
    R.rec("TC-DEPT-014", r, is_fail(r) and msg_has(r, "名称", "不能为空", "必填"))

    # 含护士的科室禁止删除：临时科室 + 临时护士
    call("POST", "/baseUserInfo/save", {"userName": "zztest29_nurse_del", "phoneNumber": "13800139030",
                                        "hospitalId": 1, "role": "005222", "status": True}, A)
    nuid = sql("select id from base_user_info where phone_number='13800139030'").splitlines()[0].strip()
    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1, "name": "ZZTEST29护士科室"}, A)
    rq = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29护士科室"}, A)
    d2 = ITEMS(rq)[0].get("id") if ITEMS(rq) else None
    call("POST", "/baseNurseInfo/save", {"userId": nuid, "nurseName": "ZZTEST29护士X", "age": "1995-05-01",
         "sex": False, "departmentId": d2, "position": "Nurse", "hospitalId": 1,
         "phoneNumber": "13800139030", "userName": "zztest29_nurse_del"}, A)
    r = call("POST", "/medicalDepartment/deleteDepartment/%s" % d2, None, A)
    R.rec("TC-DEPT-015", r, is_fail(r) and msg_has(r, "护士", "不能删除", "禁止"), "科室id=%s 护士userId=%s" % (d2, nuid))

    r = call("POST", "/medicalDepartment/save", {"hospitalId": 1, "name": "ZZTEST29临时科室"}, A)
    rq = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29临时科室"}, A)
    d3 = ITEMS(rq)[0].get("id") if ITEMS(rq) else None
    r = call("POST", "/medicalDepartment/deleteDepartment/%s" % d3, None, A)
    rq2 = call("POST", "/medicalDepartment/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29临时科室"}, A)
    R.rec("TC-DEPT-016", r, ok_true(r) and CNT(rq2) == 0, "复查=%s" % CNT(rq2))
    r = call("POST", "/medicalDepartment/deleteDepartment/999999", None, A)
    R.rec("TC-DEPT-017", r, is_fail(r) and msg_has(r, "科室不存在", "不存在"))


# ================================================================ 四、医护基本信息
def m4(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    # 001-003, 022, 023 护士列表
    r = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 10}, A)
    R.rec("TC-NURSE-001", r, ok_true(r) and any("ZZTEST29护士" in str(x.get("nurseName")) for x in ITEMS(r)), "总数=%s" % CNT(r))
    r = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29护士"}, A)
    R.rec("TC-NURSE-002", r, ok_true(r) and CNT(r) >= 1, "命中=%s" % CNT(r))
    r = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29不存在护士"}, A)
    R.rec("TC-NURSE-003", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-NURSE-022", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-NURSE-023", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))

    r = call("GET", "/baseNurseInfo/detail/%s" % ctx["nurse_user_id"], None, A)
    d = D(r) or {}
    R.rec("TC-NURSE-004", r, ok_true(r) and bool(d.get("nurseName")) and bool(d.get("phoneNumber")) and bool(d.get("departmentName", d.get("departmentId"))))
    r = call("GET", "/baseNurseInfo/detail/999999", None, A)
    R.rec("TC-NURSE-005", r, is_fail(r) and msg_has(r, "护士不存在", "不存在"))

    # 护士2：用户 + 档案
    call("POST", "/baseUserInfo/save", {"userName": "zztest29_nurse2", "phoneNumber": "13800139003",
                                        "hospitalId": 1, "role": "005222", "status": True}, A)
    n2uid = int(sql("select id from base_user_info where phone_number='13800139003'").splitlines()[0].strip())
    n2body = {"userId": str(n2uid), "nurseName": "ZZTEST29护士2", "age": "1995-05-01", "sex": False,
              "departmentId": 12, "position": "Nurse", "hospitalId": 1, "phoneNumber": "13800139003",
              "userName": "zztest29_nurse2"}
    r = call("POST", "/baseNurseInfo/save", n2body, A)
    n2id = int(sql("select id from base_nurse_info where user_id=%s order by id desc limit 1" % n2uid).splitlines()[0].strip())
    rq = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29护士2"}, A)
    R.rec("TC-NURSE-006", r, ok_true(r) and any(str(x.get("nurseId")) == str(n2id) for x in ITEMS(rq)), "护士档案id=%s" % n2id)

    r = call("POST", "/baseNurseInfo/save", {}, A)
    R.rec("TC-NURSE-008", r, is_fail(r) and msg_has(r, "不能为空", "必填", "护士姓名"))
    # 临时用户供非法用例使用
    call("POST", "/baseUserInfo/save", {"userName": "zztest29_nurse3", "phoneNumber": "13800139013",
                                        "hospitalId": 1, "role": "005222", "status": True}, A)
    n3uid = sql("select id from base_user_info where phone_number='13800139013'").splitlines()[0].strip()
    bad = dict(n2body, userId=str(n3uid), nurseName="ZZTEST29护士3", userName="zztest29_nurse3")
    r = call("POST", "/baseNurseInfo/save", dict(bad, phoneNumber="12345"), A)
    R.rec("TC-NURSE-009", r, is_fail(r) and msg_has(r, "手机号", "格式"))
    r = call("POST", "/baseNurseInfo/save", dict(bad, phoneNumber="13800139003"), A)
    R.rec("TC-NURSE-010", r, is_fail(r) and msg_has(r, "手机号已存在", "已存在", "重复"))
    r = call("POST", "/baseNurseInfo/save", dict(bad, userName="zztest29_nurse2"), A)
    R.rec("TC-NURSE-011", r, is_fail(r) and msg_has(r, "用户名已存在", "已存在", "重复"))
    r = call("POST", "/baseNurseInfo/save", dict(bad, age="2099-01-01"), A)
    R.rec("TC-NURSE-012", r, is_fail(r) and msg_has(r, "出生日期", "当前", "晚于"))
    r = call("POST", "/baseNurseInfo/save", {"id": n2id, "userId": str(n2uid), "nurseName": "ZZTEST29护士2改",
                                             "age": "1996-06-02", "sex": False, "departmentId": 12,
                                             "position": "Nurse", "hospitalId": 1, "phoneNumber": "13800139003",
                                             "userName": "zztest29_nurse2"}, A)
    rd = call("GET", "/baseNurseInfo/detail/%s" % n2uid, None, A)
    R.rec("TC-NURSE-013", r, ok_true(r) and (D(rd) or {}).get("nurseName") == "ZZTEST29护士2改",
          "详情姓名=%s" % ((D(rd) or {}).get("nurseName")))
    r = call("POST", "/baseNurseInfo/save", {"id": n2id}, A)
    R.rec("TC-NURSE-014", r, is_fail(r) and msg_has(r, "不能为空", "必填", "缺失"))
    r = call("POST", "/baseNurseInfo/save", dict(bad, departmentId=999999), A)
    R.rec("TC-NURSE-019", r, is_fail(r) and msg_has(r, "科室", "不存在", "无效"))

    # 登录/停用/启用/令牌失效
    r = call("POST", "/baseUserInfo/login", {"phoneNumber": "13800139003", "password": "139003", "loginType": "010002"})
    R.rec("TC-NURSE-007", r, ok_true(r) and bool((D(r) or {}).get("token")))
    n2token = (D(r) or {}).get("token") if ok_true(r) else N
    r = call("POST", "/baseUserInfo/save", {"id": str(n2uid), "status": False}, A)
    R.rec("TC-NURSE-015", r, ok_true(r))
    r = call("POST", "/baseUserInfo/login", {"phoneNumber": "13800139003", "password": "139003", "loginType": "010002"})
    R.rec("TC-NURSE-016", r, is_fail(r) and msg_has(r, "锁定", "停用", "禁用"))
    r = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 10}, n2token)
    R.rec("TC-NURSE-017", r, is_fail(r) and msg_has(r, "token", "失效", "登录", "锁定"))
    r = call("POST", "/baseUserInfo/save", {"id": str(n2uid), "status": True}, N if N else A)
    r2 = call("POST", "/baseUserInfo/login", {"phoneNumber": "13800139003", "password": "139003", "loginType": "010002"})
    R.rec("TC-NURSE-018", r, ok_true(r) and ok_true(r2), "重新登录=%s" % ("成功" if ok_true(r2) else "失败"))
    r = call("POST", "/baseNurseInfo/remove/%s" % n2id, None, A)
    rq = call("POST", "/baseNurseInfo/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29护士2"}, A)
    R.rec("TC-NURSE-020", r, ok_true(r) and CNT(rq) == 0, "复查=%s" % CNT(rq))
    r = call("POST", "/baseNurseInfo/remove/999999", None, A)
    R.rec("TC-NURSE-021", r, is_fail(r) and msg_has(r, "护士不存在", "不存在"))


# ================================================================ 五、患者列表 / 七、患者基本信息 公共工具
def _pat_body(user_id, address="ZZTEST29地址", age="1990-01-01", insurance="01"):
    return {"userId": str(user_id), "sex": True, "age": age, "educationType": "01",
            "insuranceType": insurance, "isEducation": False, "ethnicGroup": "1",
            "address": address, "residency": "01", "selfCareLevel": "01",
            "annualIncome": "01", "caregiver": "本人", "familyRelationships": "本人"}


def _new_user(ctx, name, phone, role="005000"):
    call("POST", "/baseUserInfo/save", {"userName": name, "phoneNumber": phone, "hospitalId": 1,
                                        "role": role, "status": True}, ctx["admin"])
    out = sql("select id from base_user_info where phone_number='%s'" % phone).splitlines()
    return int(out[0].strip()) if out else None


def _new_patient_simple(ctx, name, phone):
    uid = _new_user(ctx, name, phone)
    r = call("POST", "/basePatientInfo/save", _pat_body(uid), ctx["admin"])
    pid = sql("select id from base_patient_info where user_id=%s" % uid).splitlines()
    return uid, (int(pid[0].strip()) if pid else None), r


def _enroll_patient(ctx, name, phone, openid, tag):
    b = {"name": name, "phoneNumber": phone, "sex": True, "age": "1990-01-01",
         "educationType": "01", "insuranceType": "01", "address": "ZZTEST29地址", "cityCode": "500000",
         "districtCode": "500103", "provinceCode": "500000", "residency": "01", "code": "x",
         "hospitalId": 1, "nurseId": ctx["nurse_user_id"], "religiousStatus": False, "caregiver": "本人",
         "familyRelationships": "本人", "marriageStatus": "未婚", "openid": openid,
         "annualIncome": "01", "profession": "其他"}
    r = call("POST", "/baseUserInfo/enroll", b, ctx["admin"])
    return r, (D(r) or {}).get("userId")


def m5(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    puid, ppid = ctx["patient_user_id"], ctx["patient_id"]
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10}, A)
    R.rec("TC-PATL-001", r, ok_true(r) and CNT(r) >= 1, "总数=%s" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10, "patientName": "zztest29_pat"}, A)
    R.rec("TC-PATL-002", r, ok_true(r) and any("zztest29_pat" in str(x.get("patientName") or x.get("userName")) for x in ITEMS(r)), "返回=%s" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10, "patientName": "ZZTEST29不存在患者"}, A)
    R.rec("TC-PATL-003", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-PATL-014", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-PATL-015", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 50, "patientName": "%"}, A)
    R.rec("TC-PATL-016", r, ok_true(r) and CNT(r) == 0, "返回=%s（%% 作通配符则返回全部）" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 50}, N)
    items = ITEMS(r)
    R.rec("TC-PATL-017", r, ok_true(r) and len(items) >= 1 and all(str(x.get("userId")) == str(puid) for x in items),
          "护士可见患者userId=%s" % [x.get("userId") for x in items])

    r = call("GET", "/basePatientInfo/detail/%s" % puid, None, A)
    d = D(r) or {}
    R.rec("TC-PATL-004", r, ok_true(r) and bool(d.get("phoneNumber")) and bool(d.get("hospitalName", d.get("hospitalId"))))
    r = call("GET", "/basePatientInfo/detail/999999", None, A)
    R.rec("TC-PATL-005", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))
    r = call("GET", "/basePatientInfo/detail/%s" % puid, None, N)
    phone = str((D(r) or {}).get("phoneNumber") or "")
    R.rec("TC-PATL-018", r, ok_true(r) and "*" in phone, "护士视角手机号=%s" % phone)

    r = call("POST", "/basePatientInfo/save", {}, A)
    R.rec("TC-PATL-006", r, is_fail(r) and msg_has(r, "不能为空", "必填", "患者"))
    # 已建档患者重复建档
    r = call("POST", "/basePatientInfo/save", _pat_body(puid), A)
    R.rec("TC-PATL-007", r, is_fail(r) and msg_has(r, "已建档", "已存在"), "userId=%s" % puid)
    # 出生日期晚于当前
    u2, _, _ = _new_patient_simple(ctx, "zztest29_pat_b", "13800139021")
    r = call("POST", "/basePatientInfo/save", _pat_body(u2, age="2099-01-01"), A)
    R.rec("TC-PATL-008", r, is_fail(r) and msg_has(r, "出生日期", "晚于", "当前"))
    # 修改档案
    r = call("POST", "/basePatientInfo/save", _pat_body(puid, address="ZZTEST29地址改", age="1991-03-03", insurance="02"), A)
    rd = call("GET", "/basePatientInfo/detail/%s" % puid, None, A)
    R.rec("TC-PATL-009", r, ok_true(r) and (D(rd) or {}).get("address") == "ZZTEST29地址改",
          "详情地址=%s" % ((D(rd) or {}).get("address")))
    r = call("POST", "/basePatientInfo/save", {"id": str(ppid)}, A)
    R.rec("TC-PATL-010", r, is_fail(r) and msg_has(r, "不能为空", "必填", "缺失"))

    # 有随访记录的患者删除应禁止
    er, duid = _enroll_patient(ctx, "zztest29_pat_del", "13800139022", "zztest29_openid_del", "del")
    dpid = sql("select id from base_patient_info where user_id=%s" % duid).splitlines()
    dpid = int(dpid[0].strip()) if dpid else None
    r = call("POST", "/basePatientInfo/remove/%s" % dpid, None, A)
    R.rec("TC-PATL-011", r, is_fail(r) and msg_has(r, "随访", "禁止", "停用"), "有随访记录 档案id=%s" % dpid)
    # 无关联临时患者删除成功
    u3, p3, _ = _new_patient_simple(ctx, "zztest29_pat_tmp", "13800139023")
    r = call("POST", "/basePatientInfo/remove/%s" % p3, None, A)
    rd = call("GET", "/basePatientInfo/detail/%s" % u3, None, A)
    R.rec("TC-PATL-012", r, ok_true(r) and is_fail(rd), "复查详情 success=%s" % ((rd[1] or {}).get("success")))
    r = call("POST", "/basePatientInfo/remove/999999", None, A)
    R.rec("TC-PATL-013", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))


def m6(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-PARAM-001", r, ok_true(r) and CNT(r) >= 7, "问卷数=%s" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "量表"}, A)
    R.rec("TC-PARAM-002", r, ok_true(r) and CNT(r) >= 1 and all("量表" in str(x.get("title")) for x in ITEMS(r)), "命中=%s" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 50, "type": "003001"}, A)
    R.rec("TC-PARAM-003", r, ok_true(r) and CNT(r) >= 1 and all(str(x.get("type")) == "003001" for x in ITEMS(r)), "命中=%s" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29不存在问卷"}, A)
    R.rec("TC-PARAM-004", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 50, "title": "%"}, A)
    R.rec("TC-PARAM-005", r, ok_true(r) and CNT(r) == 0, "返回=%s（%% 作为通配符）" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": " 量表 "}, A)
    R.rec("TC-PARAM-006", r, ok_true(r) and CNT(r) >= 1, "带空格查询返回=%s" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {}, A)
    R.rec("TC-PARAM-023", r, is_fail(r) and msg_has(r, "当前页", "分页", "不能为空"))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-PARAM-024", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-PARAM-025", r, is_fail(r) and msg_has(r, "token", "登录"))

    # 基线 7 条问卷详情
    base_ids = [str(x.get("id")) for x in ITEMS(call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 50}, A))]
    okc, faild = 0, []
    for tid in base_ids:
        rr = call("POST", "/recordTemplate/queryTemplateById/%s" % tid, None, A)
        if ok_true(rr):
            okc += 1
        else:
            faild.append("%s(%s)" % (tid, (rr[1] or {}).get("message")))
    work_id = next((t for t in base_ids if ok_true(call("POST", "/recordTemplate/queryTemplateById/%s" % t, None, A))), base_ids[0])
    r0 = call("POST", "/recordTemplate/queryTemplateById/%s" % work_id, None, A)
    R.rec("TC-PARAM-007", r0, ok_true(r0) and bool((D(r0) or {}).get("title")))
    R.rec("TC-PARAM-008", (200, {"success": okc == len(base_ids), "code": "SUMMARY",
                                 "message": "共%d条，成功%d条，失败：%s" % (len(base_ids), okc, "、".join(faild))}),
          okc == len(base_ids), "基线问卷详情 成功%d/%d" % (okc, len(base_ids)))

    # 新建两道临时题目供问卷引用（避免删除问卷时误删基线题库）
    call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29题目T3", "questionType": "008002", "list": []}, A)
    call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29题目T3b", "questionType": "008002", "list": []}, A)
    rq = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 10, "description": "ZZTEST29题目T3"}, A)
    tpid = tpid2 = None
    for x in ITEMS(rq):
        if x.get("description") == "ZZTEST29题目T3":
            tpid = x.get("id")
        if x.get("description") == "ZZTEST29题目T3b":
            tpid2 = x.get("id")
    probs = [{"id": tpid, "seat": 1, "score": 10}, {"id": tpid2, "seat": 2, "score": 10}]
    t3 = {"title": "ZZTEST29问卷T3", "type": "003002", "desc": "ZZTEST29描述", "nurseId": 1, "problemList": probs}
    r = call("POST", "/recordTemplate/addTemplate", t3, A)
    rq = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29问卷T3"}, A)
    tid = None
    for x in ITEMS(rq):
        if x.get("title") == "ZZTEST29问卷T3":
            tid = x.get("id")
    R.rec("TC-PARAM-009", r, ok_true(r) and tid is not None, "问卷id=%s" % tid)
    r = call("POST", "/recordTemplate/addTemplate", {}, A)
    R.rec("TC-PARAM-010", r, is_fail(r) and msg_has(r, "标题", "类型", "描述"))
    r = call("POST", "/recordTemplate/addTemplate", {"title": "ZZTEST29问卷无题", "desc": "ZZTEST29描述", "type": "003002", "nurseId": 1, "problemList": []}, A)
    R.rec("TC-PARAM-011", r, is_fail(r) and msg_has(r, "至少", "问题"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29问卷T3"), A)
    R.rec("TC-PARAM-012", r, is_fail(r) and msg_has(r, "已存在", "重复"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29非法类型问卷", type="999"), A)
    R.rec("TC-PARAM-013", r, is_fail(r) and msg_has(r, "类型", "非法", "不合法"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29超长描述问卷", desc="描" * 520), A)
    R.rec("TC-PARAM-014", r, is_fail(r) and msg_has(r, "描述", "长度", "超", "500"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29分值越界101",
                                                        problemList=[{"id": tpid, "seat": 1, "score": 101}]), A)
    R.rec("TC-PARAM-015", r, is_fail(r) and msg_has(r, "分值", "输入不正确", "100", "0-100"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29分值负数",
                                                        problemList=[{"id": tpid, "seat": 1, "score": -5}]), A)
    R.rec("TC-PARAM-016", r, is_fail(r) and msg_has(r, "分值", "输入不正确", "100"))

    up = dict(t3, id=tid, title="ZZTEST29问卷T3改", desc="ZZTEST29描述改")
    r = call("PUT", "/recordTemplate/updateTemplate", up, A)
    rd = call("POST", "/recordTemplate/queryTemplateById/%s" % tid, None, A)
    R.rec("TC-PARAM-017", r, ok_true(r) and (D(rd) or {}).get("title") == "ZZTEST29问卷T3改",
          "详情标题=%s" % ((D(rd) or {}).get("title")))
    r = call("PUT", "/recordTemplate/updateTemplate", dict(up, type="003001"), A)
    R.rec("TC-PARAM-018", r, is_fail(r) and msg_has(r, "类型不能修改", "类型"))
    # 删除临时问卷
    r = call("DELETE", "/recordTemplate/deleteTemplate/%s" % tid, None, A)
    rd = call("POST", "/recordTemplate/queryTemplateById/%s" % tid, None, A)
    R.rec("TC-PARAM-019", r, ok_true(r) and is_fail(rd), "删除后详情 success=%s" % ((rd[1] or {}).get("success")))
    # 删除后关联题目仍应存在
    rp = call("POST", "/recordProblem/queryDetailProblem/%s" % tpid, None, A)
    R.rec("TC-PARAM-020", rp, ok_true(rp), "题目id=%s" % tpid)
    # 系统缺陷：删除临时问卷会级联误删无关基线题目，测试后立即恢复基线
    restore_baseline()
    # 被随访引用的问卷应禁止删除
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29问卷T4", problemList=[{"id": tpid, "seat": 1, "score": 10}]), A)
    rq = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29问卷T4"}, A)
    t4 = ITEMS(rq)[0].get("id") if ITEMS(rq) else None
    rr = call("POST", "/recordFollowUp/releaseRecord", {"templateId": str(t4), "patientIds": [str(ctx["patient_user_id"])],
                                                         "releaseTime": "2026-12-29 01:00:00", "deadline": "2026-12-31 20:00:00"}, A)
    r = call("DELETE", "/recordTemplate/deleteTemplate/%s" % t4, None, A)
    R.rec("TC-PARAM-021", r, is_fail(r) and msg_has(r, "引用", "随访", "禁止"), "引用问卷id=%s 发布=%s" % (t4, (rr[1] or {}).get("message")))
    r = call("DELETE", "/recordTemplate/deleteTemplate/999999", None, A)
    R.rec("TC-PARAM-022", r, is_fail(r) and msg_has(r, "问卷不存在", "不存在"))


def m7(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    puid, ppid = ctx["patient_user_id"], ctx["patient_id"]
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10}, A)
    R.rec("TC-PATI-001", r, ok_true(r) and CNT(r) >= 1, "总数=%s" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10, "patientName": "zztest29_pat"}, A)
    R.rec("TC-PATI-002", r, ok_true(r) and any("zztest29_pat" in str(x.get("patientName") or x.get("userName")) for x in ITEMS(r)), "返回=%s" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10, "patientName": "ZZTEST29无此患者"}, A)
    R.rec("TC-PATI-003", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-PATI-014", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-PATI-015", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 50}, N)
    items = ITEMS(r)
    R.rec("TC-PATI-016", r, ok_true(r) and len(items) >= 1 and all(str(x.get("userId")) == str(puid) for x in items),
          "护士可见患者userId=%s" % [x.get("userId") for x in items])
    r = call("POST", "/basePatientInfo/page", {"currentPage": 1, "pageSize": 50, "patientName": "%"}, A)
    R.rec("TC-PATI-017", r, ok_true(r) and CNT(r) == 0, "返回=%s（%% 作为通配符）" % CNT(r))

    r = call("GET", "/basePatientInfo/detail/%s" % puid, None, A)
    d = D(r) or {}
    R.rec("TC-PATI-004", r, ok_true(r) and bool(d.get("phoneNumber")) and bool(d.get("hospitalName", d.get("hospitalId"))))
    r = call("GET", "/basePatientInfo/detail/999999", None, A)
    R.rec("TC-PATI-005", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))

    r = call("POST", "/basePatientInfo/save", {}, A)
    R.rec("TC-PATI-006", r, is_fail(r) and msg_has(r, "不能为空", "必填", "患者"))
    r = call("POST", "/basePatientInfo/save", _pat_body(puid), A)
    R.rec("TC-PATI-007", r, is_fail(r) and msg_has(r, "已建档", "已存在"), "userId=%s" % puid)
    u2, _, _ = _new_patient_simple(ctx, "zztest29_pat_b2", "13800139031")
    r = call("POST", "/basePatientInfo/save", _pat_body(u2, age="2099-01-01"), A)
    R.rec("TC-PATI-008", r, is_fail(r) and msg_has(r, "出生日期", "晚于", "当前"))
    r = call("POST", "/basePatientInfo/save", _pat_body(puid, address="ZZTEST29地址改2", age="1992-02-02", insurance="02"), A)
    rd = call("GET", "/basePatientInfo/detail/%s" % puid, None, A)
    R.rec("TC-PATI-009", r, ok_true(r) and (D(rd) or {}).get("address") == "ZZTEST29地址改2",
          "详情地址=%s" % ((D(rd) or {}).get("address")))
    r = call("POST", "/basePatientInfo/save", {"id": str(ppid)}, A)
    R.rec("TC-PATI-010", r, is_fail(r) and msg_has(r, "不能为空", "必填", "缺失"))

    er, duid = _enroll_patient(ctx, "zztest29_pat_del2", "13800139032", "zztest29_openid_del2", "del2")
    dpid = sql("select id from base_patient_info where user_id=%s" % duid).splitlines()
    dpid = int(dpid[0].strip()) if dpid else None
    r = call("POST", "/basePatientInfo/remove/%s" % dpid, None, A)
    R.rec("TC-PATI-011", r, is_fail(r) and msg_has(r, "随访", "禁止", "停用"), "有随访记录 档案id=%s" % dpid)
    u3, p3, _ = _new_patient_simple(ctx, "zztest29_pat_tmp2", "13800139033")
    r = call("POST", "/basePatientInfo/remove/%s" % p3, None, A)
    rd = call("GET", "/basePatientInfo/detail/%s" % u3, None, A)
    R.rec("TC-PATI-012", r, ok_true(r) and is_fail(rd), "复查详情 success=%s" % ((rd[1] or {}).get("success")))
    r = call("POST", "/basePatientInfo/remove/999999", None, A)
    R.rec("TC-PATI-013", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))


def m8(ctx, R):
    A, P = ctx["admin"], ctx["patient"]
    r = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 10}, A)
    R.rec("TC-FAM-001", r, ok_true(r) and CNT(r) >= 1, "家属数=%s" % CNT(r))
    r = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 10, "name": "付1"}, A)
    R.rec("TC-FAM-002", r, ok_true(r) and any(str(x.get("id")) == "3" for x in ITEMS(r)), "返回=%s" % CNT(r))
    r = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 10, "name": "ZZTEST29不存在家属"}, A)
    R.rec("TC-FAM-003", r, ok_true(r) and CNT(r) == 0, "返回=%s" % CNT(r))
    r = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-FAM-019", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-FAM-020", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))

    # 管理员新增家属（需求允许管理员/护士维护）
    r = call("POST", "/baseDependentsInfo/add", {"name": "ZZTEST29家属A", "phoneNumber": "13800139041", "relation": "配偶"}, A)
    R.rec("TC-FAM-004", r, ok_true(r), "管理员新增家属")
    # 患者本人新增
    r = call("POST", "/baseDependentsInfo/add", {"name": "ZZTEST29家属A", "phoneNumber": "13800139041", "relation": "配偶"}, P)
    rq = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 20, "name": "ZZTEST29家属A"}, A)
    fam = None
    for x in ITEMS(rq):
        if x.get("name") == "ZZTEST29家属A":
            fam = x
    fid = fam.get("id") if fam else None
    R.rec("TC-FAM-005", r, ok_true(r) and fid is not None, "家属id=%s" % fid)
    r = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 20, "patientName": "zztest29_pat"}, A)
    R.rec("TC-FAM-006", r, ok_true(r) and any(str(x.get("id")) == str(fid) for x in ITEMS(r)), "返回=%s" % CNT(r))
    r = call("POST", "/baseDependentsInfo/add", {"name": "ZZTEST29家属B", "phoneNumber": "13800139041", "relation": "子女"}, P)
    R.rec("TC-FAM-007", r, is_fail(r) and msg_has(r, "手机号重复", "重复", "已存在"))
    r = call("POST", "/baseDependentsInfo/add", {"name": "ZZTEST29家属C", "phoneNumber": "12345", "relation": "子女"}, P)
    R.rec("TC-FAM-008", r, is_fail(r) and msg_has(r, "长度", "手机号", "11"))
    r = call("POST", "/baseDependentsInfo/add", {}, P)
    R.rec("TC-FAM-009", r, is_fail(r) and msg_has(r, "手机号不能为空", "名称不能为空"))
    r = call("POST", "/baseDependentsInfo/add", {"name": "ZZTEST29家属D", "phoneNumber": "13800139042", "relation": "邻居"}, P)
    R.rec("TC-FAM-010", r, is_fail(r) and msg_has(r, "关系", "非法", "枚举", "范围"))
    r = call("POST", "/baseDependentsInfo/add", {"name": "ZZTEST29家属E", "phoneNumber": "13800139043", "relation": "子女"}, P)
    R.rec("TC-FAM-011", r, ok_true(r))
    r = call("POST", "/baseDependentsInfo/add", {"name": "   ", "phoneNumber": "13800139044", "relation": "其他"}, P)
    R.rec("TC-FAM-012", r, is_fail(r) and msg_has(r, "名称不能为空", "名称"))
    r = call("POST", "/baseDependentsInfo/add", {"id": fid, "name": "ZZTEST29家属A改", "phoneNumber": "13800139045", "relation": "父母"}, P)
    rd = call("GET", "/baseDependentsInfo/detail/%s" % fid, None, A)
    R.rec("TC-FAM-013", r, ok_true(r) and (D(rd) or {}).get("name") == "ZZTEST29家属A改",
          "详情姓名=%s" % ((D(rd) or {}).get("name")))
    r = call("POST", "/baseDependentsInfo/add", {"id": 999999}, P)
    R.rec("TC-FAM-014", r, is_fail(r) and msg_has(r, "家属不存在", "不存在"))

    r = call("GET", "/baseDependentsInfo/detail/%s" % fid, None, A)
    R.rec("TC-FAM-015", r, ok_true(r) and (D(r) or {}).get("phoneNumber") == "13800139045")
    r = call("GET", "/baseDependentsInfo/detail/999999", None, A)
    R.rec("TC-FAM-016", r, is_fail(r) and msg_has(r, "家属不存在", "不存在"))
    r = call("GET", "/baseDependentsInfo/delete/%s" % fid, None, P)
    rq = call("POST", "/baseDependentsInfo/page", {"currentPage": 1, "pageSize": 50}, A)
    R.rec("TC-FAM-017", r, ok_true(r) and not any(str(x.get("id")) == str(fid) for x in ITEMS(rq)),
          "删除后是否仍含id=%s" % any(str(x.get("id")) == str(fid) for x in ITEMS(rq)))
    r = call("GET", "/baseDependentsInfo/delete/999999", None, P)
    R.rec("TC-FAM-018", r, is_fail(r) and msg_has(r, "家属不存在", "不存在"))


def m9(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-QUES-001", r, ok_true(r) and CNT(r) >= 7, "问卷数=%s" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "量表"}, A)
    R.rec("TC-QUES-002", r, ok_true(r) and CNT(r) >= 1 and all("量表" in str(x.get("title")) for x in ITEMS(r)))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 50, "type": "003001"}, A)
    R.rec("TC-QUES-003", r, ok_true(r) and CNT(r) >= 1 and all(str(x.get("type")) == "003001" for x in ITEMS(r)))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29无此问卷"}, A)
    R.rec("TC-QUES-004", r, ok_true(r) and CNT(r) == 0)
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 50, "title": "%"}, A)
    R.rec("TC-QUES-005", r, ok_true(r) and CNT(r) == 0, "返回=%s（%% 作为通配符）" % CNT(r))
    r = call("POST", "/recordTemplate/queryTemplate", {}, A)
    R.rec("TC-QUES-022", r, is_fail(r) and msg_has(r, "当前页", "分页", "不能为空"))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-QUES-023", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-QUES-024", r, is_fail(r) and msg_has(r, "token", "登录"))

    base_ids = [str(x.get("id")) for x in ITEMS(call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 50}, A))]
    okc, faild = 0, []
    for tid in base_ids:
        rr = call("POST", "/recordTemplate/queryTemplateById/%s" % tid, None, A)
        if ok_true(rr):
            okc += 1
        else:
            faild.append("%s(%s)" % (tid, (rr[1] or {}).get("message")))
    work_id = next((t for t in base_ids if ok_true(call("POST", "/recordTemplate/queryTemplateById/%s" % t, None, A))), base_ids[0])
    r0 = call("POST", "/recordTemplate/queryTemplateById/%s" % work_id, None, A)
    R.rec("TC-QUES-006", r0, ok_true(r0) and bool((D(r0) or {}).get("title")))
    R.rec("TC-QUES-007", (200, {"success": okc == len(base_ids), "code": "SUMMARY",
                                 "message": "共%d条，成功%d条，失败：%s" % (len(base_ids), okc, "、".join(faild))}),
          okc == len(base_ids), "基线问卷详情 成功%d/%d" % (okc, len(base_ids)))

    call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29题目Q3", "questionType": "008002", "list": []}, A)
    call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29题目Q3b", "questionType": "008002", "list": []}, A)
    rq = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 10, "description": "ZZTEST29题目Q3"}, A)
    qpid = qpid2 = None
    for x in ITEMS(rq):
        if x.get("description") == "ZZTEST29题目Q3":
            qpid = x.get("id")
        if x.get("description") == "ZZTEST29题目Q3b":
            qpid2 = x.get("id")
    probs = [{"id": qpid, "seat": 1, "score": 10}, {"id": qpid2, "seat": 2, "score": 10}]
    t3 = {"title": "ZZTEST29问卷Q3", "type": "003002", "desc": "ZZTEST29描述", "nurseId": 1, "problemList": probs}
    r = call("POST", "/recordTemplate/addTemplate", t3, A)
    rq = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29问卷Q3"}, A)
    qid = None
    for x in ITEMS(rq):
        if x.get("title") == "ZZTEST29问卷Q3":
            qid = x.get("id")
    R.rec("TC-QUES-008", r, ok_true(r) and qid is not None, "问卷id=%s" % qid)
    r = call("POST", "/recordTemplate/addTemplate", {}, A)
    R.rec("TC-QUES-009", r, is_fail(r) and msg_has(r, "标题", "类型", "描述"))
    r = call("POST", "/recordTemplate/addTemplate", {"title": "ZZTEST29无题问卷", "desc": "ZZTEST29描述", "type": "003002", "nurseId": 1, "problemList": []}, A)
    R.rec("TC-QUES-010", r, is_fail(r) and msg_has(r, "至少", "问题"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3), A)
    R.rec("TC-QUES-011", r, is_fail(r) and msg_has(r, "已存在", "重复"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29非法类型问卷", type="999"), A)
    R.rec("TC-QUES-012", r, is_fail(r) and msg_has(r, "类型", "非法", "不合法"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29超长描述问卷", desc="描" * 520), A)
    R.rec("TC-QUES-013", r, is_fail(r) and msg_has(r, "描述", "长度", "超", "500"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29分值越界101", problemList=[{"id": qpid, "seat": 1, "score": 101}]), A)
    R.rec("TC-QUES-014", r, is_fail(r) and msg_has(r, "分值", "输入不正确", "100"))
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29分值负数", problemList=[{"id": qpid, "seat": 1, "score": -5}]), A)
    R.rec("TC-QUES-015", r, is_fail(r) and msg_has(r, "分值", "输入不正确", "100"))

    up = dict(t3, id=qid, title="ZZTEST29问卷Q3改", desc="ZZTEST29描述改")
    r = call("PUT", "/recordTemplate/updateTemplate", up, A)
    rd = call("POST", "/recordTemplate/queryTemplateById/%s" % qid, None, A)
    R.rec("TC-QUES-016", r, ok_true(r) and (D(rd) or {}).get("title") == "ZZTEST29问卷Q3改",
          "详情标题=%s" % ((D(rd) or {}).get("title")))
    r = call("PUT", "/recordTemplate/updateTemplate", dict(up, type="003001"), A)
    R.rec("TC-QUES-017", r, is_fail(r) and msg_has(r, "类型不能修改", "类型"))
    r = call("DELETE", "/recordTemplate/deleteTemplate/%s" % qid, None, A)
    rd = call("POST", "/recordTemplate/queryTemplateById/%s" % qid, None, A)
    R.rec("TC-QUES-018", r, ok_true(r) and is_fail(rd), "删除后详情 success=%s" % ((rd[1] or {}).get("success")))
    rp = call("POST", "/recordProblem/queryDetailProblem/%s" % qpid, None, A)
    R.rec("TC-QUES-019", rp, ok_true(rp), "题目id=%s" % qpid)
    # 系统缺陷：删除临时问卷会级联误删无关基线题目，测试后立即恢复基线
    restore_baseline()
    # 被随访计划引用的问卷
    r = call("POST", "/recordTemplate/addTemplate", dict(t3, title="ZZTEST29问卷Q4", problemList=[{"id": qpid2, "seat": 1, "score": 10}]), A)
    rq = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29问卷Q4"}, A)
    q4 = ITEMS(rq)[0].get("id") if ITEMS(rq) else None
    call("POST", "/recordFollowUp/releaseRecord", {"templateId": str(q4), "patientIds": [str(ctx["patient_user_id"])],
                                                   "releaseTime": "2026-12-29 01:00:00", "deadline": "2026-12-31 20:00:00"}, A)
    r = call("DELETE", "/recordTemplate/deleteTemplate/%s" % q4, None, A)
    R.rec("TC-QUES-020", r, is_fail(r) and msg_has(r, "引用", "随访", "禁止"), "引用问卷id=%s" % q4)
    r = call("DELETE", "/recordTemplate/deleteTemplate/999999", None, A)
    R.rec("TC-QUES-021", r, is_fail(r) and msg_has(r, "问卷不存在", "不存在"))


def m10(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 10}, A)
    R.rec("TC-PROB-001", r, ok_true(r) and CNT(r) >= 88, "题库总数=%s" % CNT(r))
    r = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 30, "questionType": "008002"}, A)
    items = ITEMS(r)
    R.rec("TC-PROB-002", r, ok_true(r) and len(items) >= 1 and all(str(x.get("questionType")) == "008002" for x in items), "返回=%s" % len(items))
    r = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 20, "description": "体重"}, A)
    R.rec("TC-PROB-003", r, ok_true(r) and CNT(r) >= 1 and all("体重" in str(x.get("description")) for x in ITEMS(r)))
    r = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 20, "description": "ZZTEST29无此题目"}, A)
    R.rec("TC-PROB-004", r, ok_true(r) and CNT(r) == 0)
    r = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-PROB-021", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-PROB-022", r, is_fail(r) and msg_has(r, "token", "登录"))

    base = ITEMS(call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 1}, A))
    bpid = base[0].get("id") if base else None
    r = call("POST", "/recordProblem/queryDetailProblem/%s" % bpid, None, A)
    d = D(r) or {}
    R.rec("TC-PROB-005", r, ok_true(r) and bool(d.get("description")) and bool(d.get("questionType")))
    r = call("POST", "/recordProblem/queryDetailProblem/999999", None, A)
    R.rec("TC-PROB-006", r, is_fail(r) and msg_has(r, "问题不存在", "不存在"))

    def find_prob(desc):
        rq = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 10, "description": desc}, A)
        for x in ITEMS(rq):
            if x.get("description") == desc:
                return x.get("id")
        return None

    r = call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29A填空题", "questionType": "008002", "list": []}, A)
    p1 = find_prob("ZZTEST29A填空题")
    R.rec("TC-PROB-007", r, ok_true(r) and p1 is not None, "题目id=%s" % p1)
    single = {"description": "ZZTEST29A单选题", "questionType": "008001",
              "list": [{"description": "选项A", "optionOrder": 1, "score": 1}, {"description": "选项B", "optionOrder": 2, "score": 2}]}
    r = call("POST", "/recordProblem/addProblem", single, A)
    p2 = find_prob("ZZTEST29A单选题")
    R.rec("TC-PROB-008", r, ok_true(r) and p2 is not None, "题目id=%s" % p2)
    r = call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29单选项不足", "questionType": "008001",
                                                   "list": [{"description": "选项A", "optionOrder": 1, "score": 1}]}, A)
    R.rec("TC-PROB-009", r, is_fail(r) and msg_has(r, "选项", "不足", "至少"))
    r = call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29单选题无选项", "questionType": "008001", "list": []}, A)
    R.rec("TC-PROB-010", r, is_fail(r) and msg_has(r, "选项", "不足", "至少"))
    multi = {"description": "ZZTEST29A多选题", "questionType": "008003",
             "list": [{"description": "选项A", "optionOrder": 1, "score": 1}, {"description": "选项B", "optionOrder": 2, "score": 2}]}
    r = call("POST", "/recordProblem/addProblem", multi, A)
    R.rec("TC-PROB-011", r, ok_true(r) and find_prob("ZZTEST29A多选题") is not None)
    r = call("POST", "/recordProblem/addProblem", dict(multi, description="ZZTEST29非法题型", questionType="999"), A)
    R.rec("TC-PROB-012", r, is_fail(r) and msg_has(r, "题型", "非法"))
    r = call("POST", "/recordProblem/addProblem", dict(multi, description="", questionType="008001"), A)
    R.rec("TC-PROB-013", r, is_fail(r) and msg_has(r, "问题描述不能为空", "描述"))
    r = call("POST", "/recordProblem/addProblem", dict(multi, description="   ", questionType="008001"), A)
    R.rec("TC-PROB-014", r, is_fail(r) and msg_has(r, "问题描述不能为空", "描述"))
    r = call("POST", "/recordProblem/addProblem", {"description": "ZZTEST29空选项单选", "questionType": "008001",
                                                   "list": [{"description": "", "optionOrder": 1, "score": 1}, {"description": "选项B", "optionOrder": 2, "score": 2}]}, A)
    R.rec("TC-PROB-015", r, is_fail(r) and msg_has(r, "选项的描述不能为空", "描述"))

    r = call("POST", "/recordProblem/updateProblem", {"id": p1, "description": "ZZTEST29A填空题改", "questionType": "008002", "list": []}, A)
    rd = call("POST", "/recordProblem/queryDetailProblem/%s" % p1, None, A)
    R.rec("TC-PROB-016", r, ok_true(r) and (D(rd) or {}).get("description") == "ZZTEST29A填空题改",
          "详情题干=%s" % ((D(rd) or {}).get("description")))
    r = call("POST", "/recordProblem/updateProblem", {"id": 999999}, A)
    R.rec("TC-PROB-017", r, is_fail(r) and msg_has(r, "问题不存在", "不存在"))
    r = call("POST", "/recordProblem/deleteProblem/%s" % p1, None, A)
    rq = call("POST", "/recordProblem/queryBaseProblemByPage", {"currentPage": 1, "pageSize": 10, "description": "ZZTEST29A填空题改"}, A)
    R.rec("TC-PROB-018", r, ok_true(r) and CNT(rq) == 0, "复查=%s" % CNT(rq))
    r = call("POST", "/recordProblem/deleteProblem/999999", None, A)
    R.rec("TC-PROB-019", r, is_fail(r) and msg_has(r, "问题不存在", "不存在"))
    # 被问卷引用的题目禁止删除
    call("POST", "/recordTemplate/addTemplate", {"title": "ZZTEST29引用题目问卷", "desc": "ZZTEST29描述", "type": "003002",
                                                 "nurseId": 1, "problemList": [{"id": p2, "seat": 1, "score": 10}]}, A)
    rq = call("POST", "/recordTemplate/queryTemplate", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29引用题目问卷"}, A)
    ref_tid = ITEMS(rq)[0].get("id") if ITEMS(rq) else None
    r = call("POST", "/recordProblem/deleteProblem/%s" % p2, None, A)
    R.rec("TC-PROB-020", r, is_fail(r) and msg_has(r, "被问卷关联", "无法删除", "引用"), "引用问卷id=%s" % ref_tid)


def m11(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    puid = ctx["patient_user_id"]
    base = {"patientId": str(puid), "operationTime": "2026-12-20", "operationType": "01",
            "diagnosticType": "01", "ostomyType": "01", "operationName": "ZZTEST29手术录入",
            "attendingDoctor": "ZZTEST医生"}
    r = call("POST", "/medicalInformation/inputMedicalInfo", base, N)
    R.rec("TC-OPIN-001", r, ok_true(r))
    r = call("POST", "/medicalInformation/inputMedicalInfo", {}, N)
    R.rec("TC-OPIN-003", r, is_fail(r) and all(w in str((r[1] or {}).get("message")) for w in ["患者id", "手术时间", "手术类型", "诊断类型", "造口类型"]))
    miss = dict(base); miss.pop("patientId")
    r = call("POST", "/medicalInformation/inputMedicalInfo", miss, N)
    R.rec("TC-OPIN-004", r, is_fail(r) and msg_has(r, "患者id不能为空"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, operationTime="2026-12-20 10:00:00"), N)
    R.rec("TC-OPIN-005", r, is_fail(r) and msg_has(r, "参数格式错误"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, operationTime="abc"), N)
    R.rec("TC-OPIN-006", r, is_fail(r) and msg_has(r, "参数格式错误"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, operationType="99"), N)
    R.rec("TC-OPIN-007", r, is_fail(r) and msg_has(r, "手术术式错误", "手术"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, diagnosticType="99"), N)
    R.rec("TC-OPIN-008", r, is_fail(r) and msg_has(r, "诊断类型错误", "诊断"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, ostomyType="99"), N)
    R.rec("TC-OPIN-009", r, is_fail(r) and msg_has(r, "造口类型错误", "造口"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, patientId="999999"), N)
    R.rec("TC-OPIN-010", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", base, A)
    R.rec("TC-OPIN-011", r, is_fail(r) and msg_has(r, "没有权限", "权限"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", base)
    R.rec("TC-OPIN-012", r, is_fail(r) and msg_has(r, "token", "登录"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", base, "invalid_token_xxx")
    R.rec("TC-OPIN-013", r, is_fail(r) and msg_has(r, "token", "失效", "登录"))
    r = call("POST", "/medicalInformation/inputMedicalInfo", dict(base, operationTime="2099-01-01"), N)
    R.rec("TC-OPIN-014", r, is_fail(r) and msg_has(r, "日期", "晚于", "当前"))

    r = call("GET", "/medicalInformation/getOperationInfo/%s" % puid, None, N)
    R.rec("TC-OPIN-002", r, ok_true(r) and (D(r) or {}).get("operationName") == "ZZTEST29手术录入",
          "operationName=%s" % ((D(r) or {}).get("operationName")))
    none_uid = _new_user(ctx, "zztest29_ops_none", "13800139051", "005000")
    r = call("GET", "/medicalInformation/getOperationInfo/%s" % none_uid, None, N)
    R.rec("TC-OPIN-015", r, is_fail(r) and msg_has(r, "尚未录入", "未录入"))
    r = call("GET", "/medicalInformation/getOperationInfo/999999", None, N)
    R.rec("TC-OPIN-016", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))
    r = call("GET", "/medicalInformation/getOperationInfo/%s" % puid, None)
    R.rec("TC-OPIN-017", r, is_fail(r) and msg_has(r, "token", "登录"))


def m12(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    puid = ctx["patient_user_id"]
    rid_rows = sql("select id from medical_information where patient_id=%s order by id desc limit 1" % puid).splitlines()
    rid = int(rid_rows[0].strip()) if rid_rows else None
    r = call("GET", "/medicalInformation/getOperationInfo/%s" % puid, None, N)
    R.rec("TC-OPM-001", r, ok_true(r) and bool((D(r) or {}).get("id")), "手术记录id=%s" % rid)
    r = call("GET", "/medicalInformation/getOperationInfo/999999", None, N)
    R.rec("TC-OPM-002", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))
    r = call("GET", "/medicalInformation/getOperationInfo/%s" % puid, None)
    R.rec("TC-OPM-012", r, is_fail(r) and msg_has(r, "token", "登录"))

    upd = {"id": rid, "operationName": "ZZTEST29基础手术改", "attendingDoctor": "ZZTEST医生",
           "operationTime": "2026-12-20 00:00:00", "intoTime": "2026-12-18 00:00:00",
           "leaveTime": "2026-12-28 00:00:00", "operationType": "01", "diagnosticType": "01", "ostomyType": "01"}
    r = call("POST", "/medicalInformation/updateMedicalInfo", upd, N)
    rd = call("GET", "/medicalInformation/getOperationInfo/%s" % puid, None, N)
    R.rec("TC-OPM-003", r, ok_true(r) and (D(rd) or {}).get("operationName") == "ZZTEST29基础手术改",
          "回显手术名称=%s" % ((D(rd) or {}).get("operationName")))
    r = call("POST", "/medicalInformation/updateMedicalInfo", {}, N)
    m = str((r[1] or {}).get("message"))
    R.rec("TC-OPM-004", r, is_fail(r) and m.count("不能为空") >= 5, "必填提示条数=%d" % m.count("不能为空"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", dict(upd, operationTime="2026-12-20"), N)
    R.rec("TC-OPM-005", r, is_fail(r) and msg_has(r, "参数格式错误"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", dict(upd, operationType="99"), N)
    R.rec("TC-OPM-006", r, is_fail(r) and msg_has(r, "错误", "非法"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", dict(upd, id=999999), N)
    R.rec("TC-OPM-007", r, is_fail(r) and msg_has(r, "手术信息不存在", "不存在"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", dict(upd, intoTime="2026-12-27 00:00:00", leaveTime="2026-12-10 00:00:00"), N)
    R.rec("TC-OPM-008", r, is_fail(r) and msg_has(r, "日期", "时间", "出院", "入院"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", dict(upd, operationTime="2099-01-01 00:00:00"), N)
    R.rec("TC-OPM-009", r, is_fail(r) and msg_has(r, "手术时间", "晚于", "当前"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", {"id": rid}, N)
    R.rec("TC-OPM-010", r, is_fail(r) and m.count("不能为空") >= 5 and "不能为空" in str((r[1] or {}).get("message")))
    r = call("POST", "/medicalInformation/updateMedicalInfo", upd, A)
    R.rec("TC-OPM-011", r, is_fail(r) and msg_has(r, "没有权限", "权限"))
    r = call("POST", "/medicalInformation/updateMedicalInfo", {"id": rid})
    R.rec("TC-OPM-013", r, is_fail(r) and msg_has(r, "token", "登录"))


# ================================================================ 十三、随访记录
def m13(ctx, R):
    A = ctx["admin"]
    puid = ctx["patient_user_id"]
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-FOL-001", r, ok_true(r) and CNT(r) >= 1, "随访记录数=%s" % CNT(r))
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": 20, "patientName": "zztest29_pat"}, A)
    R.rec("TC-FOL-002", r, ok_true(r) and CNT(r) >= 1, "返回=%s" % CNT(r))
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": 20, "patientName": "ZZTEST29无此人"}, A)
    R.rec("TC-FOL-003", r, ok_true(r) and CNT(r) == 0)
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": 20, "status": "002002"}, A)
    R.rec("TC-FOL-012", r, ok_true(r) and CNT(r) == 0, "已完成记录=%s" % CNT(r))
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": 20, "status": "999999"}, A)
    R.rec("TC-FOL-013", r, (is_fail(r)) or (ok_true(r) and CNT(r) == 0), "返回=%s" % CNT(r))
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-FOL-016", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {}, A)
    R.rec("TC-FOL-017", r, is_fail(r) and msg_has(r, "当前页", "分页", "不能为空"))
    r = call("POST", "/recordFollowUp/queryBasicRecordByPage", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-FOL-018", r, is_fail(r) and msg_has(r, "token", "登录"))

    r = call("GET", "/recordFollowUp/queryRecordById/999999", None, A)
    R.rec("TC-FOL-005", r, is_fail(r) and msg_has(r, "随访记录不存在", "不存在"))

    tpl = "1773558628339548160"
    rl = {"templateId": tpl, "patientIds": [str(puid)], "releaseTime": "2026-12-29 01:00:00", "deadline": "2026-12-31 20:00:00"}
    r = call("POST", "/recordFollowUp/releaseRecord", {}, A)
    R.rec("TC-FOL-006", r, is_fail(r) and msg_has(r, "问卷模板", "患者", "开始时间"))
    r = call("POST", "/recordFollowUp/releaseRecord", dict(rl, releaseTime="2026-12-30 00:00:00", deadline="2026-12-29 00:00:00"), A)
    R.rec("TC-FOL-007", r, is_fail(r) and msg_has(r, "开始时间", "结束时间", "时间"))
    r = call("POST", "/recordFollowUp/releaseRecord", dict(rl, patientIds=[str(ctx["nurse_user_id"])]), A)
    R.rec("TC-FOL-008", r, is_fail(r) and msg_has(r, "不是患者", "患者"))
    r = call("POST", "/recordFollowUp/releaseRecord", dict(rl, templateId=999999), A)
    R.rec("TC-FOL-009", r, is_fail(r) and msg_has(r, "问卷模板不存在", "不存在"))
    before = int(sql("select count(*) from record_follow_up where patient_id=%s" % puid).splitlines()[0])
    r = call("POST", "/recordFollowUp/releaseRecord", rl, A)
    after = int(sql("select count(*) from record_follow_up where patient_id=%s" % puid).splitlines()[0])
    newid = sql("select id from record_follow_up where patient_id=%s order by id desc limit 1" % puid).splitlines()
    newid = int(newid[0].strip()) if newid else None
    R.rec("TC-FOL-010", r, ok_true(r) and after == before + 1, "新增随访记录id=%s" % newid)
    rd4 = call("GET", "/recordFollowUp/queryRecordById/%s" % newid, None, A)
    R.rec("TC-FOL-004", rd4, ok_true(rd4) and bool(D(rd4)), "记录id=%s" % newid)
    r = call("POST", "/recordFollowUp/releaseRecord", rl, A)
    after2 = int(sql("select count(*) from record_follow_up where patient_id=%s" % puid).splitlines()[0])
    R.rec("TC-FOL-011", r, (is_fail(r)) or after2 == after, "重复提交前=%d 后=%d" % (after, after2))
    r = call("POST", "/recordFollowUp/deleteRecord/%s" % newid, None, A)
    rd = call("GET", "/recordFollowUp/queryRecordById/%s" % newid, None, A)
    R.rec("TC-FOL-014", r, ok_true(r) and (is_fail(rd) or not D(rd)), "删除后详情 success=%s" % ((rd[1] or {}).get("success")))
    r = call("POST", "/recordFollowUp/deleteRecord/999999", None, A)
    R.rec("TC-FOL-015", r, is_fail(r) and msg_has(r, "随访记录不存在", "不存在"))
    r = call("POST", "/recordFollowUp/queryFollowUpPatient/999999", None, A)
    R.rec("TC-FOL-019", r, is_fail(r) and msg_has(r, "患者不存在", "不存在"))


# ================================================================ 十四、宣教知识管理
def m14(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-KNO-001", r, ok_true(r) and CNT(r) >= 4, "知识点数=%s" % CNT(r))
    r = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "护理"}, A)
    R.rec("TC-KNO-002", r, ok_true(r) and CNT(r) >= 1 and all("护理" in str(x.get("title")) for x in ITEMS(r)), "命中=%s" % CNT(r))
    r = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "%"}, A)
    R.rec("TC-KNO-003", r, ok_true(r) and CNT(r) == 0, "返回=%s（%% 作为通配符）" % CNT(r))
    r = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29无此文章"}, A)
    R.rec("TC-KNO-004", r, ok_true(r) and CNT(r) == 0)
    r = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-KNO-021", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-KNO-022", r, is_fail(r) and msg_has(r, "token", "登录"))

    k = {"title": "ZZTEST29知识A", "fileurl": "upload/zztest.png", "reading": 0, "attention": 0, "content": "<p>ZZTEST内容</p>"}
    r = call("POST", "/knowledgePush/addKnowledge", k, A)
    rq = call("POST", "/knowledgePush/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29知识A"}, A)
    kid = None
    for x in ITEMS(rq):
        if x.get("title") == "ZZTEST29知识A":
            kid = x.get("id")
    R.rec("TC-KNO-005", r, ok_true(r) and kid is not None, "知识id=%s" % kid)
    r = call("POST", "/knowledgePush/addKnowledge", {}, A)
    R.rec("TC-KNO-006", r, is_fail(r) and msg_has(r, "内容不能为空", "标题不能为空"))
    r = call("POST", "/knowledgePush/addKnowledge", {"title": "ZZTEST29无封面知识", "reading": 0, "attention": 0, "content": "<p>无封面</p>"}, A)
    R.rec("TC-KNO-007", r, is_fail(r) and msg_has(r, "封面", "fileurl", "上传"))
    r = call("POST", "/knowledgePush/addKnowledge", {"title": "   ", "fileurl": "upload/zztest.png", "reading": 0, "attention": 0, "content": "<p>x</p>"}, A)
    R.rec("TC-KNO-008", r, is_fail(r) and msg_has(r, "标题不能为空", "标题"))
    r = call("POST", "/knowledgePush/addKnowledge", {"title": "ZZTEST29" + "长" * 100, "fileurl": "upload/zztest.png", "reading": 0, "attention": 0, "content": "<p>x</p>"}, A)
    R.rec("TC-KNO-009", r, is_fail(r) and msg_has(r, "长度", "100", "超"))
    r = call("POST", "/knowledgePush/addKnowledge", {"title": "ZZTEST29负阅读量", "fileurl": "upload/zztest.png", "reading": -1, "attention": 0, "content": "<p>x</p>"}, A)
    R.rec("TC-KNO-010", r, is_fail(r) and msg_has(r, "阅读量", "非负", "负数"))
    r = call("POST", "/knowledgePush/addKnowledge", {"title": "ZZTEST29负关注度", "fileurl": "upload/zztest.png", "reading": 0, "attention": -1, "content": "<p>x</p>"}, A)
    R.rec("TC-KNO-011", r, is_fail(r) and msg_has(r, "关注度", "非负", "负数"))

    r = call("PUT", "/knowledgePush/updateKnowledge", {"id": kid, "title": "ZZTEST29知识A改", "fileurl": "upload/zztest.png",
                                                        "reading": 0, "attention": 0, "content": "<p>ZZTEST内容改</p>"}, A)
    rd = call("GET", "/knowledgePush/selectKnowledgeById/%s" % kid, None, A)
    R.rec("TC-KNO-012", r, ok_true(r) and (D(rd) or {}).get("title") == "ZZTEST29知识A改",
          "详情标题=%s" % ((D(rd) or {}).get("title")))
    r = call("PUT", "/knowledgePush/updateKnowledgeStatus", {"id": kid, "status": "000002"}, A)
    rd = call("GET", "/knowledgePush/selectKnowledgeById/%s" % kid, None, A)
    R.rec("TC-KNO-013", r, ok_true(r) and str((D(rd) or {}).get("status")) == "000002",
          "详情状态=%s" % ((D(rd) or {}).get("status")))
    r = call("PUT", "/knowledgePush/updateKnowledgeStatus", {"id": kid, "status": "000002"}, A)
    R.rec("TC-KNO-014", r, is_fail(r) and msg_has(r, "审核中", "已审核", "不能"), "已通过再次审核")
    r = call("PUT", "/knowledgePush/updateKnowledgeStatus", {"id": kid, "status": "000009"}, A)
    R.rec("TC-KNO-015", r, is_fail(r) and msg_has(r, "状态", "非法"), "非法状态000009")
    r = call("PUT", "/knowledgePush/updateReadingVolume", {"id": kid, "readingVolume": 5}, A)
    rd = call("GET", "/knowledgePush/selectKnowledgeById/%s" % kid, None, A)
    reading = (D(rd) or {}).get("reading")
    R.rec("TC-KNO-016", r, ok_true(r) and reading in (5, 6), "详情阅读量=%s" % reading)
    rd = call("GET", "/knowledgePush/selectKnowledgeById/%s" % kid, None, A)
    d = D(rd) or {}
    R.rec("TC-KNO-017", rd, ok_true(rd) and all(x in d for x in ("title",)) and ("reading" in d or "readingVolume" in d))
    r = call("GET", "/knowledgePush/selectKnowledgeById/999999", None, A)
    R.rec("TC-KNO-018", r, is_fail(r) and msg_has(r, "文章不存在", "不存在"))
    r = call("DELETE", "/knowledgePush/deleteKnowledgeById/%s" % kid, None, A)
    rd = call("GET", "/knowledgePush/selectKnowledgeById/%s" % kid, None, A)
    R.rec("TC-KNO-019", r, ok_true(r) and (is_fail(rd) or not D(rd)))
    r = call("DELETE", "/knowledgePush/deleteKnowledgeById/999999", None, A)
    R.rec("TC-KNO-020", r, is_fail(r) and msg_has(r, "文章不存在", "不存在"))


# ================================================================ 十五、公益活动发布
def m15(ctx, R):
    A = ctx["admin"]
    r = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": 20}, A)
    R.rec("TC-ACT-001", r, ok_true(r) and CNT(r) >= 1, "活动数=%s" % CNT(r))
    r = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "“胃”您守护，健康“肠”伴——打造“五心”精品护理"}, A)
    R.rec("TC-ACT-002", r, ok_true(r) and any(str(x.get("id")) == "7" for x in ITEMS(r)), "返回=%s" % CNT(r))
    r = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "%"}, A)
    R.rec("TC-ACT-003", r, ok_true(r) and CNT(r) == 0, "返回=%s（%% 作为通配符）" % CNT(r))
    r = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": 20, "beginTime": "2024-07-01 00:00:00", "endTime": "2024-07-31 23:59:59"}, A)
    R.rec("TC-ACT-004", r, ok_true(r) and CNT(r) == 1, "返回=%s" % CNT(r))
    r = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": -1}, A)
    R.rec("TC-ACT-021", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-ACT-022", r, is_fail(r) and msg_has(r, "token", "登录"))

    a = {"title": "ZZTEST29活动A", "fileurl": "upload/zztest.png", "hospitalId": 1,
         "beginTime": "2026-12-30 00:00:00", "endTime": "2027-01-05 00:00:00", "personNumber": 10,
         "content": "<p>ZZTEST内容</p>"}
    r = call("POST", "/activeInfo/addActive", a, A)
    rq = call("POST", "/activeInfo/queryByPage", {"currentPage": 1, "pageSize": 20, "title": "ZZTEST29活动A"}, A)
    aid = None
    for x in ITEMS(rq):
        if x.get("title") == "ZZTEST29活动A":
            aid = x.get("id")
    R.rec("TC-ACT-005", r, ok_true(r) and aid is not None, "活动id=%s" % aid)
    r = call("POST", "/activeInfo/addActive", {}, A)
    R.rec("TC-ACT-006", r, is_fail(r) and msg_has(r, "不能为空"))
    r = call("POST", "/activeInfo/addActive", dict(a, title="ZZTEST29活动倒置", beginTime="2026-12-30 00:00:00", endTime="2026-12-29 00:00:00"), A)
    R.rec("TC-ACT-007", r, is_fail(r) and msg_has(r, "开始日期", "结束日期", "开始时间", "结束时间"))
    r = call("POST", "/activeInfo/addActive", dict(a, title="ZZTEST29活动人数0", personNumber=0), A)
    R.rec("TC-ACT-008", r, is_fail(r) and msg_has(r, "人数", "正整数"))
    r = call("POST", "/activeInfo/addActive", dict(a, title="ZZTEST29活动人数负", personNumber=-1), A)
    R.rec("TC-ACT-009", r, is_fail(r) and msg_has(r, "人数", "正整数"))
    r = call("POST", "/activeInfo/addActive", dict(a, title="ZZTEST29" + "长" * 100), A)
    R.rec("TC-ACT-010", r, is_fail(r) and msg_has(r, "长度", "100", "超"))
    r = call("POST", "/activeInfo/addActive", dict(a, title="ZZTEST29活动医院不存在", hospitalId=999999), A)
    R.rec("TC-ACT-011", r, is_fail(r) and msg_has(r, "医院", "无效", "不存在"))

    r = call("GET", "/activeInfo/selectKnowledgeById/%s" % aid, None, A)
    R.rec("TC-ACT-012", r, ok_true(r) and bool(D(r)))
    r = call("GET", "/activeInfo/selectKnowledgeById/999999", None, A)
    R.rec("TC-ACT-013", r, is_fail(r) and msg_has(r, "活动不存在", "不存在"))
    r = call("PUT", "/activeInfo/updateKnowledgeStatus", {"id": aid, "status": "000002"}, A)
    R.rec("TC-ACT-014", r, ok_true(r))
    r = call("PUT", "/activeInfo/updateKnowledgeStatus", {"id": aid, "status": "000002"}, A)
    R.rec("TC-ACT-015", r, is_fail(r) and msg_has(r, "审核中", "已审核", "不能"))
    r = call("PUT", "/activeInfo/updateKnowledgeStatus", {"id": aid, "status": "000009"}, A)
    R.rec("TC-ACT-016", r, is_fail(r) and msg_has(r, "状态", "非法"))
    r = call("PUT", "/activeInfo/updateActive", dict(a, id=aid, title="ZZTEST29活动A改"), A)
    rd = call("GET", "/activeInfo/selectKnowledgeById/%s" % aid, None, A)
    R.rec("TC-ACT-017", r, ok_true(r) and (D(rd) or {}).get("title") == "ZZTEST29活动A改",
          "详情标题=%s" % ((D(rd) or {}).get("title")))
    r = call("POST", "/activeInfo/updateReadingVolume/%s" % aid, None, A)
    R.rec("TC-ACT-018", r, r[0] == 200 and ok_true(r), "HTTP=%s" % r[0])
    r = call("POST", "/activeInfo/deleteById/%s" % aid, None, A)
    rd = call("GET", "/activeInfo/selectKnowledgeById/%s" % aid, None, A)
    R.rec("TC-ACT-019", r, ok_true(r) and (is_fail(rd) or not D(rd)))
    r = call("POST", "/activeInfo/deleteById/999999", None, A)
    R.rec("TC-ACT-020", r, is_fail(r) and msg_has(r, "活动不存在", "不存在"))


# ================================================================ 十六、人工咨询
def m16(ctx, R):
    A, N = ctx["admin"], ctx["nurse"]
    puid, nuid = ctx["patient_user_id"], ctx["nurse_user_id"]
    # 夹具：患者向本科室护士发一条未回复留言（与真实业务一致的初始数据）
    sql("insert into chat_consultation_record(patient_id, nurse_id, content, grade, status, create_time, update_time, is_view, version) "
        "values (%s, %s, 'ZZTEST29患者留言', NULL, 0, now(), now(), 0, 0);" % (puid, nuid))
    cid = int(sql("select id from chat_consultation_record where patient_id=%s and nurse_id=%s order by id desc limit 1" % (puid, nuid)).splitlines()[0])
    r = call("POST", "/chatConsultationRecord/getNurseHistoryChat", {"currentPage": 1, "pageSize": 10}, N)
    R.rec("TC-CHAT-001", r, ok_true(r) and any(str(x.get("id")) == str(cid) for x in ITEMS(r)), "留言id=%s 返回=%s" % (cid, CNT(r)))
    r = call("POST", "/chatConsultationRecord/getNurseHistoryChat", {}, N)
    R.rec("TC-CHAT-002", r, is_fail(r) and msg_has(r, "当前页", "分页", "不能为空"), "空请求体")
    r = call("POST", "/chatConsultationRecord/getNurseHistoryChat", {"currentPage": 1, "pageSize": -1}, N)
    R.rec("TC-CHAT-003", r, is_fail(r) and msg_has(r, "分页", "参数", "非法"))
    r = call("POST", "/chatConsultationRecord/getNurseHistoryChat", {"currentPage": 1, "pageSize": 10})
    R.rec("TC-CHAT-016", r, is_fail(r) and msg_has(r, "token", "登录"))

    r = call("POST", "/chatConsultationRecord/queryChatByNurse", {"currentPage": 1, "pageSize": 10, "patientId": str(puid)}, N)
    R.rec("TC-CHAT-004", r, ok_true(r) and any(str(x.get("patientId")) == str(puid) for x in ITEMS(r)))
    r = call("POST", "/chatConsultationRecord/queryChatByNurse", {"currentPage": 1, "pageSize": 10}, N)
    R.rec("TC-CHAT-005", r, is_fail(r) and msg_has(r, "patientId", "患者", "不能为空"))
    r = call("POST", "/chatConsultationRecord/queryChatByNurse", {"currentPage": 1, "pageSize": 10, "patientId": 999999}, N)
    R.rec("TC-CHAT-006", r, (is_fail(r) and msg_has(r, "不存在")) or (ok_true(r) and CNT(r) == 0), "返回=%s" % CNT(r))
    r = call("POST", "/chatConsultationRecord/queryPatientChat", {"currentPage": 1, "pageSize": 10, "patientId": str(puid)}, N)
    R.rec("TC-CHAT-007", r, ok_true(r))
    r = call("GET", "/chatConsultationRecord/queryById/%s" % cid, None, A)
    R.rec("TC-CHAT-008", r, ok_true(r) and bool(D(r)))
    r = call("GET", "/chatConsultationRecord/queryById/999999", None, A)
    R.rec("TC-CHAT-009", r, is_fail(r) and msg_has(r, "留言不存在", "不存在"))
    r = call("GET", "/chatConsultationRecord/queryById/abc", None, A)
    R.rec("TC-CHAT-010", r, is_fail(r) and msg_has(r, "参数类型错误", "类型"))
    r = call("POST", "/chatConsultationRecord/insertChatInfo", {"id": cid, "content": "ZZTEST29护士回复"}, N)
    rd = call("GET", "/chatConsultationRecord/queryById/%s" % cid, None, A)
    has_reply = "ZZTEST29护士回复" in json.dumps(D(rd) or {}, ensure_ascii=False)
    R.rec("TC-CHAT-011", r, ok_true(r) and has_reply, "详情含回复=%s" % has_reply)
    r = call("POST", "/chatConsultationRecord/insertChatInfo", {"id": cid, "content": ""}, N)
    R.rec("TC-CHAT-012", r, is_fail(r) and msg_has(r, "内容不能为空", "不能为空"))
    r = call("POST", "/chatConsultationRecord/insertChatInfo", {"content": "ZZTEST29无上下文"}, N)
    R.rec("TC-CHAT-013", r, is_fail(r) and (msg_has(r, "不能为空", "缺失", "患者") or code_is(r, "INVALID_PARAM")), "无上下文写入")
    r = call("POST", "/chatConsultationRecord/getNurseInfo", {}, N)
    R.rec("TC-CHAT-014", r, ok_true(r), "护士调用")
    r = call("POST", "/chatConsultationRecord/getNurseInfo", {}, A)
    R.rec("TC-CHAT-015", r, is_fail(r) and msg_has(r, "没有权限", "权限"))


MODULES = {"m1": m1, "m2": m2, "m3": m3, "m4": m4, "m5": m5, "m6": m6, "m7": m7, "m8": m8,
           "m9": m9, "m10": m10, "m11": m11, "m12": m12, "m13": m13, "m14": m14, "m15": m15, "m16": m16}






def main():
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    do_clean = "--no-clean" not in sys.argv
    if do_clean:
        cleanup_db(restore=True)
    ctx = {}
    setup(ctx)
    R = Recorder()
    names = only or sorted(MODULES.keys())
    for name in names:
        fn = MODULES.get(name)
        if not fn:
            continue
        print("=== %s ===" % name)
        try:
            fn(ctx, R)
        except Exception as e:
            import traceback
            traceback.print_exc()
        R.save()
    R.save({"fixtures": {k: v for k, v in ctx.items() if isinstance(v, (str, int))}})
    if "--keep" not in sys.argv:
        cleanup_db(restore=True)


if __name__ == "__main__":
    main()
