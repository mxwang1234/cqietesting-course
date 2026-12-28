#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""企业级测试用例生成器。

输入：需求评审修订版 .md
输出：<文档名>.testcases.json（插件主数据）、<文档名>.testcases.md（人读版）

字段规范见 references/用例文档格式.md，质量门禁见 references/用例质量门禁.md。
"""

import argparse
import datetime
import json
import os
import re
import sys

VALID_PRIO = ("P0", "P1", "P2", "P3")
VALID_TYPE = ("功能", "异常", "边界", "权限", "性能", "兼容")
STATUS_INIT = "未执行"


def setup_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def write_text(path, text):
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def brief(s, limit=24):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if len(s) <= limit else s[:limit] + "…"


def is_table_row(line):
    t = line.strip()
    return t.startswith("|") and t.count("|") >= 2


def is_sep_row(line):
    t = line.strip()
    return bool(re.match(r"^\|[\s:\-|]+\|?$", t)) and "-" in t


def split_row(line):
    t = line.strip()
    if t.startswith("|"):
        t = t[1:]
    if t.endswith("|"):
        t = t[:-1]
    return [c.strip() for c in t.split("|")]


def parse_tables(lines):
    out = []
    i, n = 0, len(lines)
    while i < n:
        if is_table_row(lines[i]) and i + 1 < n and is_sep_row(lines[i + 1]):
            header = split_row(lines[i])
            rows = []
            j = i + 2
            while j < n and is_table_row(lines[j]):
                if not is_sep_row(lines[j]):
                    rows.append((j + 1, split_row(lines[j])))
                j += 1
            out.append({"start": i + 1, "header": header, "rows": rows})
            i = j
        else:
            i += 1
    return out


def clean_module(raw):
    t = re.sub(r"\*\*[^*]+\*\*", "", str(raw))
    t = re.sub(r"[（(][^）)]*[）)]", "", t)
    t = re.sub(r"(需求细化文档|需求规格说明书|需求文档|需求说明书|评审修订版|测试用例式|反面示例)", "", t)
    t = t.strip(" -—_（）()　")
    return t or "未命名模块"


def detect_module(lines, doc_name):
    for line in lines:
        m = re.search(r"所属模块\s*[|｜:：]\s*([^|｜\n]+)", line)
        if m and m.group(1).strip():
            return clean_module(m.group(1))
    for line in lines:
        m = re.search(r"\*\*模块\*\*\s*[:：]\s*(.+)$", line)
        if m and m.group(1).strip():
            return clean_module(m.group(1))
    for line in lines:
        m = re.match(r"\|\s*模块\s*\|\s*([^|]+)\|", line)
        if m and m.group(1).strip():
            return clean_module(m.group(1))
    for line in lines:
        m = re.match(r"^#\s+(.+)$", line)
        if m:
            return clean_module(m.group(1))
    return clean_module(os.path.splitext(doc_name)[0])


def detect_project(lines):
    for line in lines:
        m = re.search(r"\*\*项目\*\*\s*[:：]\s*(.+)$", line)
        if m:
            return m.group(1).strip()
        m = re.search(r"项目\s*\|\s*([^|]+)\|", line)
        if m:
            return m.group(1).strip()
    return ""


def collect(doc_text):
    lines = doc_text.splitlines()
    data = {"funcs": [], "rules": [], "fields": [], "excs": [], "accs": [], "nfrs": []}
    for t in parse_tables(lines):
        head = " ".join(t["header"])
        if "功能编号" in head or ("功能点" in head and "编号" in head):
            for _, row in t["rows"]:
                if len(row) < 2 or not row[0]:
                    continue
                data["funcs"].append({
                    "id": row[0], "name": row[1],
                    "desc": row[2] if len(row) > 2 else "",
                    "actor": row[3] if len(row) > 3 else "",
                    "prio": row[4] if len(row) > 4 else "中",
                })
        elif "规则编号" in head:
            for _, row in t["rows"]:
                if len(row) < 2 or not row[0]:
                    continue
                data["rules"].append({"id": row[0], "text": row[1],
                                      "ref": row[2] if len(row) > 2 else ""})
        elif "场景" in head and ("系统行为" in head or "行为" in head):
            for _, row in t["rows"]:
                if not row:
                    continue
                data["excs"].append({"scene": row[0],
                                     "behavior": row[1] if len(row) > 1 else "",
                                     "tip": row[2] if len(row) > 2 else ""})
        elif "字段" in head and ("必填" in head or "校验" in head):
            for _, row in t["rows"]:
                if not row:
                    continue
                data["fields"].append({"name": row[0],
                                       "required": row[1] if len(row) > 1 else "",
                                       "rule": row[2] if len(row) > 2 else ""})
        elif "验收" in head:
            for _, row in t["rows"]:
                if len(row) < 2:
                    continue
                data["accs"].append({"id": row[0], "text": row[1],
                                     "ref": row[2] if len(row) > 2 else ""})
        elif "指标" in head and ("目标" in head or "测量" in head):
            for _, row in t["rows"]:
                if len(row) < 2:
                    continue
                data["nfrs"].append({"metric": row[0], "target": row[1],
                                     "cond": row[2] if len(row) > 2 else ""})
    return data


def build_cases(data, module, prefix):
    cases = []
    titles = set()

    def add(title, typ, prio, pre, steps, exp, trace):
        if title in titles:
            return
        titles.add(title)
        pre_list = [p for p in pre if p]
        step_list = [s for s in steps if s]
        exp_list = [e for e in exp if e]
        if not pre_list:
            pre_list = ["已登录系统，具备「%s」相关操作权限" % module]
        if len(step_list) < 2:
            step_list = step_list + ["按需求描述执行「%s」相关操作" % title,
                                     "核对页面结果、提示信息与数据"]
        if not exp_list:
            exp_list = ["操作成功，结果与需求描述一致，无报错"]
        cases.append({
            "id": "",
            "title": title,
            "module": module,
            "priority": prio if prio in VALID_PRIO else "P1",
            "type": typ if typ in VALID_TYPE else "功能",
            "precondition": pre_list,
            "steps": step_list,
            "expected": exp_list,
            "trace": trace or "未标注",
            "status": STATUS_INIT,
            "actual": "",
            "executor": "",
            "executedAt": "",
            "bugId": "",
        })

    base_pre = ["已登录系统，具备「%s」相关操作权限" % module,
                "依赖的基础数据（科室/角色/账号）处于启用状态"]

    for fc in data["funcs"]:
        name, desc = fc["name"], fc["desc"]
        text = name + " " + desc
        prio = {"高": "P0", "中": "P1", "低": "P2"}.get(fc["prio"], "P1")
        add("%s-正常流程" % name, "功能", prio, list(base_pre),
            ["进入「%s」页面" % module,
             "执行「%s」：%s" % (name, desc or "按需求描述完成操作"),
             "提交并保存",
             "回到列表核对本次操作结果"],
            ["「%s」执行成功，界面无报错" % name,
             "列表或详情中数据与输入一致",
             "操作日志新增一条对应记录"],
            fc["id"])

        if re.search(r"新增|编辑|保存|录入|维护", text):
            add("%s-必填为空" % name, "异常", "P0", list(base_pre),
                ["进入「%s」页面并打开「%s」表单" % (module, name),
                 "全部必填字段留空",
                 "点击保存"],
                ["保存被阻止，停留在当前页面",
                 "每个空字段高亮并提示「XX不能为空」",
                 "列表条数不变，数据库无新增记录"],
                fc["id"])
            add("%s-格式非法或超长" % name, "边界", "P1", list(base_pre),
                ["进入「%s」页面并打开「%s」表单" % (module, name),
                 "在文本字段输入超过长度上限 1 个字符的内容，在格式字段输入非法字符",
                 "点击保存"],
                ["保存被阻止并提示合法格式与长度",
                 "已填字段值保留，不清空",
                 "列表条数不变"],
                fc["id"])
            add("%s-重复提交" % name, "异常", "P2", list(base_pre),
                ["进入「%s」页面并打开「%s」表单" % (module, name),
                 "填写合法内容后连续点击保存两次",
                 "刷新列表核对记录数"],
                ["只生成一条记录，第二次提交被拦截或幂等返回首次结果",
                 "提示「请勿重复提交」或直接显示首次结果",
                 "列表与数据库均只有一条记录"],
                fc["id"])

        if re.search(r"列表|查询|筛选|分页", text):
            add("%s-默认列表加载" % name, "功能", "P1", list(base_pre),
                ["进入「%s」页面" % module, "不输入任何筛选条件", "观察列表首屏"],
                ["默认展示第一页数据，按约定字段顺序排列",
                 "分页信息显示总条数与当前页",
                 "无数据时显示空状态提示"],
                fc["id"])
            add("%s-组合筛选" % name, "功能", "P1", list(base_pre),
                ["进入「%s」页面" % module, "同时选择两个筛选条件并查询", "清空其中一个条件再次查询"],
                ["筛选结果同时满足所选条件",
                 "清空条件后结果集相应扩大",
                 "无匹配数据时显示空结果提示，不报错"],
                fc["id"])

        if re.search(r"导入|批量", text):
            add("%s-模板导入成功" % name, "功能", "P1", list(base_pre),
                ["下载最新导入模板", "按模板填写 10 条合法数据并保存为 xlsx", "上传并确认导入"],
                ["导入完成提示成功条数 10、失败 0",
                 "列表新增 10 条记录且字段与文件一致",
                 "操作日志记录导入人、时间、文件"],
                fc["id"])
            add("%s-部分失败回执" % name, "异常", "P0", list(base_pre),
                ["准备 5 条合法数据 + 2 条重复唯一键 + 1 条格式错误数据",
                 "上传并确认导入", "下载失败回执"],
                ["合法 5 条成功入库",
                 "失败回执逐行给出失败原因与行号",
                 "失败行不影响合法行入库"],
                fc["id"])
            add("%s-超出单次上限" % name, "边界", "P2", list(base_pre),
                ["构造超过单次上限 1 条的导入文件", "上传并确认导入"],
                ["系统拒绝导入并提示单次上限",
                 "不产生部分入库的脏数据",
                 "提示文案说明拆分方式"],
                fc["id"])

        if re.search(r"状态|停用|启用|删除", text):
            add("%s-停用即时生效" % name, "功能", "P0", list(base_pre),
                ["将目标对象状态改为停用",
                 "用该对象账号尝试登录并访问业务页面",
                 "查看关联绑定关系"],
                ["停用即时生效，下一次请求即被拒绝",
                 "登录被拒绝并提示账号已停用",
                 "关联绑定关系按规则失效，历史数据保留可查"],
                fc["id"])
            add("%s-删除策略" % name, "功能", "P1", list(base_pre),
                ["对存在关联数据的对象执行删除", "在列表与详情中查询该对象", "用相同唯一键再次新增"],
                ["按需求策略执行（物理/逻辑删除）",
                 "逻辑删除时历史数据仍可查询但不可编辑",
                 "唯一键能否复用与需求一致"],
                fc["id"])

        if re.search(r"账号", text):
            add("%s-账号生成与登录" % name, "功能", "P0", list(base_pre),
                ["新增一条医护档案并保存", "用系统生成的账号与初始密码登录", "首次登录修改密码"],
                ["账号生成规则与需求一致，与用户管理入口不重复",
                 "初始密码可登录，首次登录强制改密",
                 "账号与档案归属关系正确"],
                fc["id"])

    for e in data["excs"][:8]:
        prio = "P0" if re.search(r"必填|权限|重复", e["scene"]) else "P1"
        add("异常场景-%s" % e["scene"], "异常", prio,
            ["已登录系统，具备「%s」操作权限" % module,
             "已准备触发「%s」的测试数据" % e["scene"]],
            ["进入「%s」页面" % module,
             "构造场景：%s" % e["scene"],
             "执行提交操作"],
            ["系统行为：%s" % (e["behavior"] or "按需求定义处理"),
             "提示文案：%s" % (e["tip"] or "按需求定义"),
             "异常数据未被写入，操作日志有记录"],
            "异常与边界表")

    add("权限-未登录访问被拦截", "权限", "P0",
        ["浏览器处于未登录状态或会话已过期"],
        ["直接访问「%s」页面 URL" % module,
         "观察跳转与提示",
         "登录后再访问同一 URL"],
        ["未登录访问跳转登录页，不暴露业务数据",
         "登录后正常进入并有权限校验",
         "越权日志有记录"],
        "RQ-SEC-01")
    add("权限-越权访问他人数据被拒绝", "权限", "P0",
        ["已用低权限账号登录（普通医护）",
         "已知他人数据的主键或详情 URL"],
        ["用低权限账号访问他人数据的详情 URL",
         "尝试提交修改他人数据的请求"],
        ["请求被拒绝（无权限页或 403），不返回他人数据",
         "数据未被修改",
         "越权行为写入审计日志"],
        "RQ-SEC-01")

    for n in data["nfrs"][:4]:
        add("性能-%s" % n["metric"], "性能", "P2",
            ["测试环境数据量按测量条件准备：%s" % (n["cond"] or "按需求定义"),
             "压测工具与监控已就绪"],
            ["按「%s」条件发起请求并采集响应时间" % (n["cond"] or "目标并发"),
             "持续运行并记录错误率"],
            ["实测值满足目标：%s" % n["target"],
             "无超时与错误响应，CPU/内存无异常增长"],
            "非功能需求补充表")

    traces = " ".join(c["trace"] for c in cases)
    for a in data["accs"]:
        if a["id"] and a["id"] in traces:
            continue
        add("验收-%s" % brief(a["text"]), "功能", "P1",
            ["测试环境已部署，前置数据已准备"],
            ["按验收标准执行：%s" % a["text"],
             "记录实际结果并与标准比对"],
            [a["text"], "实际结果与验收标准一致，无偏差"],
            a["id"] or "验收标准")

    traces = " ".join(c["trace"] for c in cases)
    for r in data["rules"]:
        if r["id"] and r["id"] in traces:
            continue
        add("规则校验-%s" % brief(r["text"]), "异常", "P1", list(base_pre),
            ["在「%s」页面执行与规则「%s」相关的操作" % (module, brief(r["text"], 18)),
             "观察系统处理结果与提示"],
            ["系统按规则处理：%s" % r["text"],
             "无不满足规则的记录产生，日志可查"],
            r["id"])

    if not cases:
        return cases

    pfx = prefix
    for i, c in enumerate(cases):
        c["id"] = "TC-%s-%03d" % (pfx, i + 1)
    return cases


def gate(cases, data):
    checks = []

    def chk(cid, name, ok, note):
        checks.append((cid, name, bool(ok), note))

    chk("TC-SC-01", "用例数量", len(cases) >= 8, "共 %d 条" % len(cases))

    ids = [c["id"] for c in cases]
    titles = [c["title"] for c in cases]
    chk("TC-SC-02", "唯一性", len(set(ids)) == len(ids) and len(set(titles)) == len(titles),
        "编号 %d 个 / 标题 %d 个" % (len(set(ids)), len(set(titles))))

    bad_id = [c["id"] for c in cases if not re.match(r"^TC-[A-Z0-9]+-\d{3}$", c["id"])]
    chk("TC-SC-03", "编号规范", not bad_id, "不合规：%s" % ("、".join(bad_id) or "无"))

    chk("TC-SC-04", "优先级合法", all(c["priority"] in VALID_PRIO for c in cases),
        "取值均在 P0-P3")
    chk("TC-SC-05", "类型合法", all(c["type"] in VALID_TYPE for c in cases),
        "取值均在 功能/异常/边界/权限/性能/兼容")

    bad_shape = [c["id"] for c in cases
                 if len(c["precondition"]) < 1 or len(c["steps"]) < 2 or len(c["expected"]) < 1]
    chk("TC-SC-06", "要素完整", not bad_shape, "缺要素：%s" % ("、".join(bad_shape) or "无"))

    chk("TC-SC-07", "可追溯", all(c["trace"] and c["trace"] != "未标注" for c in cases),
        "全部用例有追溯来源")

    chk("TC-SC-08", "初始状态", all(c["status"] == STATUS_INIT and c["actual"] == ""
                                   and c["executor"] == "" and c["executedAt"] == ""
                                   and c["bugId"] == "" for c in cases),
        "状态均为未执行，回写字段为空")

    traces = " ".join(c["trace"] for c in cases)
    miss_f = [f["id"] for f in data["funcs"] if f["id"] and f["id"] not in traces]
    chk("TC-SC-09", "功能点覆盖", not miss_f, "未覆盖功能点：%s" % ("、".join(miss_f) or "无"))

    types = set(c["type"] for c in cases)
    chk("TC-SC-10", "异常边界权限覆盖",
        {"异常", "边界", "权限"}.issubset(types), "已覆盖类型：%s" % "、".join(sorted(types)))

    miss_r = [r["id"] for r in data["rules"] if r["id"] and r["id"] not in traces]
    chk("TC-SC-11", "规则覆盖", not miss_r, "未覆盖规则：%s" % ("、".join(miss_r) or "无"))
    return checks


def render_md(meta, cases):
    out = []
    out.append("# %s 测试用例\n" % meta["module"])
    out.append("| 项 | 内容 |")
    out.append("|---|---|")
    out.append("| 项目 | %s |" % (meta["project"] or "—"))
    out.append("| 模块 | %s |" % meta["module"])
    out.append("| 来源需求 | %s |" % meta["source"])
    out.append("| 生成日期 | %s |" % meta["generatedAt"])
    out.append("| 生成工具 | %s |" % meta["generator"])
    out.append("| 用例总数 | %d |" % meta["count"])
    out.append("")
    out.append("## 用例清单\n")
    out.append("| 编号 | 模块 | 优先级 | 类型 | 标题 | 执行情况 | 执行结果 | 缺陷编号 |")
    out.append("|---|---|---|---|---|---|---|---|")
    for c in cases:
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s |"
                   % (c["id"], c["module"], c["priority"], c["type"], c["title"],
                      c["status"], c["actual"] or "—", c["bugId"] or "—"))
    out.append("")
    out.append("## 用例明细\n")
    for c in cases:
        out.append("### %s %s\n" % (c["id"], c["title"]))
        out.append("- 优先级：%s ｜ 类型：%s ｜ 追溯：%s" % (c["priority"], c["type"], c["trace"]))
        out.append("- 前置条件：")
        for i, p in enumerate(c["precondition"]):
            out.append("  %d. %s" % (i + 1, p))
        out.append("- 测试步骤：")
        for i, s in enumerate(c["steps"]):
            out.append("  %d. %s" % (i + 1, s))
        out.append("- 预期结果：")
        for i, e in enumerate(c["expected"]):
            out.append("  %d. %s" % (i + 1, e))
        out.append("- 执行情况：%s ｜ 执行结果：%s ｜ 缺陷：%s" % (c["status"], c["actual"] or "—", c["bugId"] or "—"))
        out.append("")
    return "\n".join(out)


def main(argv=None):
    setup_stdout()
    ap = argparse.ArgumentParser(description="企业级测试用例生成器")
    ap.add_argument("doc", help="需求评审修订版 .md")
    ap.add_argument("--out-dir", dest="out_dir", default=None,
                    help="输出目录（默认：输入文档同目录的 用例结果/）")
    ap.add_argument("--prefix", default=None, help="用例编号前缀，默认取功能点编号中段")
    ap.add_argument("--force", action="store_true", help="跳过评审修订版检查（不推荐）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.doc):
        print("找不到文档：%s" % args.doc)
        return 2

    doc_path = os.path.abspath(args.doc)
    doc_name = os.path.basename(doc_path)
    stem = os.path.splitext(doc_name)[0]
    doc_text = read_text(doc_path)
    lines = doc_text.splitlines()

    if not args.force and ("修订版" not in doc_name and "评审修订版" not in doc_text):
        print("输入不是需求评审修订版：%s" % doc_name)
        print("请先运行 requirement-review 生成修订版，再生成用例；确需跳过的用 --force。")
        return 2

    if not args.force:
        m = re.search(r"\|\s*结论\s*\|\s*([^|\n]+)\|", doc_text)
        if m and "退回修改" in m.group(1):
            print("修订版评审结论为「退回修改」，不能作为用例生成输入：%s" % doc_name)
            print("请先按评审报告整改需求并重新评审（通过或有条件通过）后再生成用例。")
            return 2

    module = detect_module(lines, doc_name)
    project = detect_project(lines)
    data = collect(doc_text)
    if not data["funcs"]:
        print("未找到功能点清单（功能编号列），请先补齐需求修订版的功能点表。")
        return 2

    prefix = args.prefix
    if not prefix:
        parts = data["funcs"][0]["id"].split("-")
        prefix = parts[1] if len(parts) > 1 else "GEN"
        prefix = re.sub(r"[^A-Za-z0-9]", "", prefix).upper() or "GEN"

    cases = build_cases(data, module, prefix)

    today = datetime.date.today().isoformat()
    meta = {
        "project": project,
        "module": module,
        "source": doc_name,
        "generatedAt": today,
        "generator": "testcase-generation",
        "count": len(cases),
    }

    out_dir = args.out_dir or os.path.join(os.path.dirname(doc_path), "用例结果")
    json_path = os.path.join(out_dir, "%s.testcases.json" % stem)
    md_path = os.path.join(out_dir, "%s.testcases.md" % stem)

    checks = gate(cases, data)
    ok = all(c[2] for c in checks)

    payload = {"meta": meta, "cases": cases, "qualityGate": [
        {"id": c[0], "name": c[1], "ok": c[2], "note": c[3]} for c in checks]}
    write_text(json_path, json.dumps(payload, ensure_ascii=False, indent=2))
    write_text(md_path, render_md(meta, cases))

    if not args.quiet:
        print("=" * 68)
        print("用例生成：%s" % doc_name)
        print("模块：%s   前缀：TC-%s   用例数：%d" % (module, prefix, len(cases)))
        p0 = sum(1 for c in cases if c["priority"] == "P0")
        p1 = sum(1 for c in cases if c["priority"] == "P1")
        p2 = sum(1 for c in cases if c["priority"] == "P2")
        p3 = sum(1 for c in cases if c["priority"] == "P3")
        print("优先级分布：P0 %d / P1 %d / P2 %d / P3 %d" % (p0, p1, p2, p3))
        print("JSON：%s" % json_path)
        print("MD  ：%s" % md_path)
        print("-" * 68)
        for cid, name, ok_, note in checks:
            print("%s %s %s  %s" % (cid, "通过" if ok_ else "失败", name, note))
        print("质量门禁：%s" % ("通过" if ok else "未通过"))
    else:
        print("%s | 用例 %d 条 | 门禁 %s" % (doc_name, len(cases), "通过" if ok else "未通过"))

    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
